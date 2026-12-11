import json,subprocess,unittest
from app.registry import ROOT,NODE

class ImageEditorRendererTests(unittest.TestCase):
 def evaluate(self,expression):
  program="const R=require('./public/image-renderer.js');const state={crop:{x:0,y:0,w:1,h:1},output:{width:400,height:300}};"+expression
  result=subprocess.run([NODE,'-e',program],cwd=ROOT,capture_output=True,text=True,check=True);return json.loads(result.stdout)
 def test_neutral_adjustments_preserve_rgba(self):
  self.assertEqual(self.evaluate("let a=new Uint8ClampedArray([20,50,100,128,255,100,0,255]);R.adjustPixels(a,2,1,{exposure:0,contrast:100,saturation:100});process.stdout.write(JSON.stringify([...a]));"),[20,50,100,128,255,100,0,255])
 def test_light_adjustments_change_pixels_without_changing_alpha(self):
  result=self.evaluate("const run=o=>[...R.adjustPixels(new Uint8ClampedArray([40,80,120,75]),1,1,{exposure:0,contrast:100,saturation:100,...o})];process.stdout.write(JSON.stringify([run({exposure:1}),run({saturation:50}),run({contrast:125})]));")
  self.assertEqual(result[0],[80,160,240,75]);self.assertLess(result[1][2]-result[1][0],80);self.assertLess(result[2][0],40);self.assertTrue(all(row[3]==75 for row in result))
 def test_crop_ratios_use_native_pixels_without_upscaling(self):
  result=self.evaluate("process.stdout.write(JSON.stringify([...Object.keys(R.ratios),'original'].map(key=>{const crop=R.cropForRatio(1200,800,key);return {crop,ratio:R.ratioValue(key,1200,800),output:R.outputForCrop(1200,800,crop)};}))); ")
  for item in result:
   crop=item['crop'];self.assertGreaterEqual(crop['x'],0);self.assertGreaterEqual(crop['y'],0);self.assertLessEqual(crop['x']+crop['w'],1.000001);self.assertLessEqual(crop['y']+crop['h'],1.000001);self.assertAlmostEqual(crop['w']*1200/(crop['h']*800),item['ratio']);self.assertLessEqual(item['output']['width'],1200);self.assertLessEqual(item['output']['height'],800)
   self.assertLessEqual(abs(item['output']['width']-item['output']['height']*item['ratio']),1.5)
 def test_free_crop_keeps_native_pixels_and_does_not_reset_on_free_ratio(self):
  result=self.evaluate("const crop={x:.25,y:.1,w:.5,h:.5};process.stdout.write(JSON.stringify({layout:R.layout({...state,crop},800,600),output:R.outputForCrop(800,600,crop),free:R.cropForRatio(800,600,'free',crop)}));")
  self.assertEqual([result['layout'][k] for k in ['sx','sy','sw','sh']],[200,60,400,300]);self.assertEqual(result['output'],{'width':400,'height':300});self.assertEqual(result['free'],{'x':.25,'y':.1,'w':.5,'h':.5})
 def test_constrained_drags_all_quadrants_stay_inside_and_preserve_ratio(self):
  result=self.evaluate("const ends=[{x:1.2,y:1.3},{x:-.2,y:1.3},{x:-.2,y:-.3},{x:1.3,y:-.2}];process.stdout.write(JSON.stringify(Object.keys(R.ratios).flatMap(key=>ends.map(end=>({crop:R.cropFromDrag({x:.5,y:.5},end,key,1200,800),ratio:R.ratioValue(key,1200,800)})))));")
  for item in result:
   crop=item['crop'];self.assertIsNotNone(crop);self.assertGreaterEqual(crop['x'],0);self.assertGreaterEqual(crop['y'],0);self.assertLessEqual(crop['x']+crop['w'],1.000001);self.assertLessEqual(crop['y']+crop['h'],1.000001);self.assertAlmostEqual(crop['w']*1200/(crop['h']*800),item['ratio'])
 def test_vertical_and_horizontal_drags_do_not_collapse_with_ratio(self):
  value=self.evaluate("process.stdout.write(JSON.stringify([{x:.3,y:.8},{x:.8,y:.3},{x:.3,y:.1},{x:.1,y:.3}].map(end=>R.cropFromDrag({x:.3,y:.3},end,'1:1',1200,800))));")
  for crop in value:self.assertIsNotNone(crop);self.assertGreater(crop['w'],0);self.assertGreater(crop['h'],0);self.assertAlmostEqual(crop['w']*1200,crop['h']*800)
 def test_move_and_corner_hit_testing(self):
  value=self.evaluate("const c={x:.2,y:.3,w:.4,h:.5};process.stdout.write(JSON.stringify({moved:R.moveCrop(c,.9,-.8),hits:[R.hitCrop(c,{x:.2,y:.3},600,400),R.hitCrop(c,{x:.6,y:.8},600,400),R.hitCrop(c,{x:.4,y:.5},600,400),R.hitCrop(c,{x:.95,y:.95},600,400),R.hitCrop({x:0,y:0,w:1,h:1},{x:.5,y:.5},600,400)]}));")
  self.assertEqual(value['moved'],{'x':.6,'y':0,'w':.4,'h':.5});self.assertEqual(value['hits'],['nw','se','move','draw','draw'])
 def test_clicks_and_tiny_drags_keep_existing_crop(self):
  value=self.evaluate("process.stdout.write(JSON.stringify([R.cropFromDrag({x:.2,y:.2},{x:.2,y:.2},'free',800,600),R.cropFromDrag({x:.2,y:.2},{x:.201,y:.201},'1:1',800,600)]));")
  self.assertEqual(value,[None,None])
 def test_exact_output_dimensions_and_preview_limit(self):
  result=self.evaluate("state.output={width:1600,height:1000};process.stdout.write(JSON.stringify([R.layout(state,800,600),R.layout(state,800,600,800)]));")
  self.assertEqual([(item['width'],item['height']) for item in result],[(1600,1000),(800,500)])
 def test_invalid_geometry_and_limits_rejected(self):
  value=self.evaluate("let cases=[{output:{width:9000,height:100}},{output:{width:8192,height:8192}},{crop:{x:.8,y:0,w:.5,h:1}},{output:{width:NaN,height:4}}];process.stdout.write(JSON.stringify(cases.map(change=>{try{R.validate({...state,...change});return false;}catch{return true;}}))); ")
  self.assertEqual(value,[True]*4)
