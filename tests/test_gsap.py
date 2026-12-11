import unittest,time
from app.gsap_motion import GsapMotion
from app.wheel_animation import OPEN_SCALE,OPEN_ROTATION
class GsapTests(unittest.TestCase):
 def test_notice_enter_exit_and_wheel_animations_remain_independent(self):
  motion=GsapMotion()
  try:
   motion.send(6,2,reset=True,opening=True);generation=motion.send_notice(True,reset=True)
   frames=[];wheel_done=False;notice_done=False;end=time.monotonic()+4
   while time.monotonic()<end:
    wheel=motion.latest_frame();notice=motion.latest_notice_frame()
    if wheel:wheel_done=wheel['weights'][2]>.999 and wheel['opening']['scale']==1
    if notice:
     frames.append(notice);notice_done=notice['done'] and notice['opacity']==1
    if wheel_done and notice_done:break
    time.sleep(.008)
   self.assertTrue(wheel_done and notice_done);self.assertTrue(any(0<f['opacity']<1 and -8<f['offset']<0 for f in frames))
   motion.send_notice(False);motion.stop();frames=[];end=time.monotonic()+3
   while time.monotonic()<end:
    frame=motion.latest_notice_frame()
    if frame:
     frames.append(frame)
     if frame['done'] and frame['opacity']==0:break
    time.sleep(.008)
   self.assertEqual(frames[-1]['offset'],-6);self.assertTrue(frames[-1]['done']);self.assertTrue(any(0<f['opacity']<1 for f in frames))
   self.assertEqual(generation,1)
  finally:motion.close()
 def test_notice_latest_request_wins_and_reduced_motion_has_no_offset(self):
  motion=GsapMotion()
  try:
   motion.send_notice(True,reset=True);motion.send_notice(False);generation=motion.send_notice(True,reduced=True)
   end=time.monotonic()+3;frame=None
   while time.monotonic()<end:
    frame=motion.latest_notice_frame()
    if frame is not None:break
    time.sleep(.008)
   self.assertIsNotNone(frame);self.assertEqual(frame['generation'],generation);self.assertTrue(frame['done']);self.assertEqual((frame['opacity'],frame['offset']),(1,0))
  finally:motion.close()
 def until(self,motion,predicate):
  end=time.monotonic()+4;frames=[]
  while time.monotonic()<end:
   frame=motion.latest()
   if frame is not None:
    frames.append(frame)
    if predicate(frame):return frames
   time.sleep(.012)
  self.fail('GSAP did not reach requested state')
 def test_gsap_animates_actual_native_weights(self):
  motion=GsapMotion()
  try:
   motion.send(8,2,reset=True);frames=self.until(motion,lambda frame:frame[2]>.999)
   self.assertTrue(any(0<frame[2]<1 for frame in frames));self.assertTrue(all(abs(frames[-1][i])<.001 for i in range(8) if i!=2))
   motion.send(8,6);frames=self.until(motion,lambda f:f[6]>.999 and f[2]<.001);self.assertEqual(len(frames[-1]),8)
  finally:motion.close()
  self.assertIsNotNone(motion.process.poll())
 def test_latest_hover_wins_and_reduced_motion(self):
  motion=GsapMotion()
  try:
   motion.send(6,0,reset=True);motion.send(6,4);motion.send(6,1,reduced=True);frames=self.until(motion,lambda f:f[1]>.999)
   self.assertTrue(all(abs(frames[-1][i])<.001 for i in range(6) if i!=1));motion.send(6,reset=True,reduced=True);self.until(motion,lambda f:all(abs(x)<.001 for x in f))
  finally:motion.close()
 def test_opening_has_intermediate_pose_and_finishes_during_hover(self):
  motion=GsapMotion()
  try:
   motion.send(8,reset=True,opening=True)
   poses=[];end=time.monotonic()+3;retargeted=False
   while time.monotonic()<end:
    frame=motion.latest_frame()
    if frame is not None:
     pose=frame['opening'];poses.append(pose)
     if OPEN_SCALE<pose['scale']<1 and not retargeted:motion.send(8,3);retargeted=True
     if retargeted and pose=={'scale':1,'rotation':0} and frame['weights'][3]>.999:break
    time.sleep(.008)
   self.assertTrue(retargeted);self.assertTrue(any(OPEN_SCALE<p['scale']<1 and OPEN_ROTATION<p['rotation']<0 for p in poses))
   self.assertAlmostEqual(poses[-1]['scale'],1,places=5);self.assertAlmostEqual(poses[-1]['rotation'],0,places=5)
  finally:motion.close()
 def test_opening_reduced_motion_and_cancel_reopen(self):
  motion=GsapMotion()
  try:
   motion.send(6,reset=True,opening=True);motion.stop();motion.send(8,reset=True,reduced=True,opening=True)
   end=time.monotonic()+3;frame=None
   while time.monotonic()<end:
    frame=motion.latest_frame()
    if frame is not None:break
    time.sleep(.008)
   self.assertIsNotNone(frame);self.assertEqual(frame['opening'],{'scale':1,'rotation':0});self.assertEqual(frame['weights'],[0]*8)
  finally:motion.close()
if __name__=='__main__':unittest.main()
