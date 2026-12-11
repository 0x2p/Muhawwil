import json,os,tempfile,time,unittest
from pathlib import Path
from unittest.mock import patch
from app import history,operations,server

class OperationsTests(unittest.TestCase):
 def setUp(self):
  self.temp=tempfile.TemporaryDirectory(dir=server.ROOT/'test-results');self.addCleanup(self.temp.cleanup);self.root=Path(self.temp.name)
  self.jobs=self.root/'jobs';self.jobs.mkdir();self.patch=patch.object(history,'DATABASE',self.root/'history.sqlite3');self.patch.start();self.addCleanup(self.patch.stop)
 def job(self,number,state='completed',count=1,results=1,**fields):
  return dict(id=f'{number:032x}',state=state,label='PNG to JPG',format='jpg',count=count,created=number,progress=100 if state=='completed' else 0,inputNames=['source.png']*count,results=[{'name':f'output-{n}.jpg','size':20} for n in range(results)] if state=='completed' else [],savedPaths=[],**fields)
 def test_idempotent_history_merge_and_batch_counts_are_not_result_counts(self):
  merged=self.job(1,count=3,results=1);split=self.job(2,count=1,results=4)
  for job in (merged,split):operations.record(job);operations.record(job);history.record(job)
  for _ in range(3):
   value=operations.activity(self.jobs);self.assertEqual(value['summary'],dict(total=2,completed=2,active=0,failed=0,cancelled=0,inputs=4,results=5))
  self.assertEqual(len(history.entries()),2)
 def test_reset_persists_without_erasing_history_or_reimporting_old_attempts(self):
  completed=self.job(1);operations.record(completed);history.record(completed)
  operations.record(self.job(2,'failed'));operations.record(self.job(3,'cancelled'))
  result=self.jobs/'saved.jpg';result.write_bytes(b'original output')
  operations.reset();operations.reset()
  for _ in range(2):
   operations.import_previous_jobs(self.jobs);history.import_previous_jobs(self.jobs)
   value=operations.activity(self.jobs);self.assertEqual(value['summary']['total'],0);self.assertEqual(value['jobs'],[])
  operations.record(completed)  # A late repeat write still belongs to the old attempt.
  self.assertEqual(operations.activity(self.jobs)['summary']['total'],0)
  self.assertEqual(len(history.entries()),1);self.assertEqual(result.read_bytes(),b'original output')
  operations.record(self.job(4));self.assertEqual(operations.activity(self.jobs)['summary']['completed'],1)
  self.assertIsNotNone(operations.get(completed['id']))
 def test_reset_rejects_active_jobs_from_either_process_without_hiding_anything(self):
  operations.record(self.job(1));operations.record(self.job(2,'running',source='wheel'))
  with self.assertRaises(ValueError):operations.reset()
  value=operations.activity(self.jobs);self.assertEqual(value['summary']['total'],2);self.assertEqual(value['summary']['active'],1)
  operations.record(self.job(2,'completed',source='wheel'));operations.reset()
  self.assertEqual(operations.activity(self.jobs)['summary']['total'],0)
 def test_all_states_and_100_percent_requires_a_terminal_commit(self):
  for number,state in enumerate(('queued','running','failed','cancelled','completed'),1):operations.record(self.job(number,state))
  folder=self.jobs/f'{2:032x}';folder.mkdir();(folder/'status.json').write_text(json.dumps({'state':'completed','progress':100}))
  value=operations.activity(self.jobs);self.assertEqual(value['summary']['active'],2);self.assertEqual(value['summary']['completed'],1)
  active=next(job for job in value['jobs'] if job['id']==f'{2:032x}');self.assertEqual(active['state'],'running');self.assertEqual(active['progress'],99)
  self.assertEqual(value['summary']['failed'],1);self.assertEqual(value['summary']['cancelled'],1)
 def test_summary_is_not_limited_to_visible_recent_rows_and_survives_cache_removal(self):
  for number in range(1,106):operations.record(self.job(number))
  value=operations.activity(self.jobs);self.assertEqual(value['summary']['completed'],105);self.assertEqual(len(value['jobs']),100)
  self.assertTrue(all(not job['cacheAvailable'] for job in value['jobs']));self.assertEqual(operations.activity(self.jobs)['summary']['completed'],105)
 def test_dead_or_reused_owner_is_failed_instead_of_staying_active(self):
  operations.record(self.job(1,'running',ownerPid=12345,ownerStarted='old'))
  with patch.object(operations,'identity',return_value='new'):value=operations.activity(self.jobs)
  self.assertEqual(value['summary']['active'],0);self.assertEqual(value['summary']['failed'],1);self.assertEqual(value['summary']['completed'],0)
 def test_cancelled_operation_cannot_be_resurrected_by_late_worker_or_cache_import(self):
  job=self.job(1,'running');operations.record(job);operations.request_cancel(job['id'])
  with patch.object(server,'JOBS',self.jobs):server.finish_job(job,'completed')
  self.assertEqual(operations.get(job['id'])['state'],'cancelled');self.assertEqual(history.entries(),[])
  folder=self.jobs/job['id'];folder.mkdir();(folder/'status.json').write_text(json.dumps({'state':'completed','results':[]}))
  (folder/'request.json').write_text(json.dumps({'tool':'image','format':'jpg','files':[]}))
  history.import_previous_jobs(self.jobs);self.assertEqual(history.entries(),[]);self.assertEqual(operations.activity(self.jobs)['summary']['cancelled'],1)
 def test_queued_cancel_is_immediate_and_completion_time_is_stable(self):
  job=self.job(1,'queued');operations.record(job);self.assertEqual(operations.request_cancel(job['id'])['state'],'cancelled')
  complete=self.job(2);history.record(complete);first=history.entries()[0]['completed'];history.record(complete)
  self.assertEqual(history.entries()[0]['completed'],first)
 def test_old_failed_cache_import_does_not_duplicate_completed_history(self):
  completed=self.job(1);history.record(completed)
  folder=self.jobs/f'{2:032x}';folder.mkdir()
  (folder/'request.json').write_text(json.dumps({'tool':'image','format':'jpg','files':[{'name':'broken.png','format':'png'}]}))
  (folder/'status.json').write_text(json.dumps({'state':'failed','message':'Invalid input'}))
  operations.import_previous_jobs(self.jobs);operations.import_previous_jobs(self.jobs)
  value=operations.activity(self.jobs);self.assertEqual(value['summary']['total'],2);self.assertEqual(value['summary']['completed'],1);self.assertEqual(value['summary']['failed'],1)
