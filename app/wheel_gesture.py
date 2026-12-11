"""Testable configured-key hold gesture; no mouse drag is required."""
class ShiftHold:
 def __init__(self,delay=.08):self.delay=delay;self.since=None;self.fired=False
 def update(self,pressed,eligible,now):
  if not pressed:self.since=None;self.fired=False;return False
  if not eligible:self.since=None;return False
  if self.since is None:self.since=now
  if not self.fired and now-self.since>=self.delay:self.fired=True;return True
  return False
