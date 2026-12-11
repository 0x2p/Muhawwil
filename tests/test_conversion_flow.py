"""Exercise the production destination router against actual engine capabilities."""
import json, subprocess, unittest
from app.registry import NODE, ROOT, capabilities, conversion_label

class ConversionFlowTests(unittest.TestCase):
 def routes(self,*formats):
  code="const flow=require('./public/conversion-flow.js');const data=JSON.parse(process.argv[1]);process.stdout.write(JSON.stringify(flow.routes(data.tools,data.formats)));"
  result=subprocess.run([NODE,'-e',code,json.dumps({'tools':capabilities(),'formats':formats})],cwd=ROOT,capture_output=True,text=True,check=True)
  return {route['format']:route['tool'] for route in json.loads(result.stdout)}
 def test_image_destination_selects_correct_engine(self):
  routes=self.routes('png');self.assertEqual(routes['jpg'],'image');self.assertEqual(routes['pdf'],'images_pdf');self.assertEqual(routes['ico'],'icon');self.assertNotIn('png',routes);self.assertNotIn('auto',routes)
 def test_pdf_renders_pages_instead_of_extracting_embedded_images(self):
  routes=self.routes('pdf');self.assertEqual(routes['png'],'pdf_images');self.assertEqual(routes['txt'],'pdf_text');self.assertNotIn('pdf',routes)
 def test_json_uses_table_for_spreadsheets_and_data_for_xml(self):
  routes=self.routes('json');self.assertEqual(routes['xlsx'],'table');self.assertEqual(routes['xml'],'data')
 def test_mixed_files_offer_only_shared_engines(self):
  routes=self.routes('png','pdf');self.assertEqual(routes,{'zip':'archive_pack','tar':'archive_pack','tar.gz':'archive_pack'});self.assertEqual(self.routes(),{})
 def test_labels_are_compact_and_pdf_operations_stay_distinct(self):
  tools={t['id']:t for t in capabilities()}
  self.assertEqual(conversion_label(tools['image'],[{'format':'png'}],'jpg'),'PNG to JPG')
  self.assertEqual(conversion_label(tools['archive_pack'],[{'format':'png'},{'format':'pdf'}],'zip'),'FILES to ZIP')
  self.assertEqual(conversion_label(tools['pdf_merge'],[{'format':'pdf'}],'pdf'),tools['pdf_merge']['label'])

