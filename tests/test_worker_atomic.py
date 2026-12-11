import json,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from app.worker import atomic

class WorkerAtomicTests(unittest.TestCase):
 def test_reader_sharing_conflict_preserves_snapshot_then_retries(self):
  with tempfile.TemporaryDirectory() as folder:
   path=Path(folder)/'status.json';atomic(path,{'progress':2});replace=Path.replace;calls=[]
   def busy(temp,target):
    calls.append(1)
    if len(calls)==1:
     self.assertEqual(json.loads(path.read_text())['progress'],2);raise PermissionError('reader has status open')
    return replace(temp,target)
   with patch.object(Path,'replace',busy),patch('app.worker.time.sleep'):atomic(path,{'progress':90})
   self.assertEqual(len(calls),2);self.assertEqual(json.loads(path.read_text())['progress'],90);self.assertFalse(path.with_suffix('.tmp').exists())
 def test_permanent_denial_stops_after_bounded_retry(self):
  with tempfile.TemporaryDirectory() as folder:
   path=Path(folder)/'status.json';atomic(path,{'progress':2})
   with patch.object(Path,'replace',side_effect=PermissionError('denied')) as replace,patch('app.worker.time.sleep'),self.assertRaises(PermissionError):atomic(path,{'progress':90})
   self.assertEqual(replace.call_count,12);self.assertEqual(json.loads(path.read_text())['progress'],2)
