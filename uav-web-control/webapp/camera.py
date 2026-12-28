"""Single latest-frame worker. JPEG encoding never runs on the ROS thread."""
import io
import threading
import time
from PIL import Image


def encode_image(msg, width=640):
    modes={'rgb8':('RGB','RGB',3),'bgr8':('RGB','BGR',3),
           'rgba8':('RGBA','RGBA',4),'bgra8':('RGBA','BGRA',4),'mono8':('L','L',1)}
    if msg.encoding.lower() not in modes:
        raise ValueError('Chưa hỗ trợ encoding '+msg.encoding+' (hỗ trợ rgb8/bgr8/rgba8/bgra8/mono8)')
    mode,raw,bpp=modes[msg.encoding.lower()]
    if not (0 < msg.width <= 4096 and 0 < msg.height <= 4096):
        raise ValueError('Kích thước ảnh không hợp lệ')
    if msg.step < msg.width*bpp or msg.step*msg.height>64*1024*1024 or len(msg.data)<msg.step*msg.height:
        raise ValueError('Dữ liệu ảnh/stride không hợp lệ')
    img=Image.frombytes(mode,(msg.width,msg.height),bytes(msg.data),'raw',raw,msg.step,1)
    img.thumbnail((width,480),Image.Resampling.BILINEAR)
    if img.mode!='RGB':img=img.convert('RGB')
    out=io.BytesIO();img.save(out,format='JPEG',quality=75)
    return out.getvalue(),img.size


class Camera:
    def __init__(self, note=None):
        self.condition=threading.Condition()
        self.enabled=False
        self.generation=0
        self.pending=None
        self.jpeg=None
        self.width=self.height=0
        self.received_wall=None
        self.processing_ms=None
        self.error=None
        self.thread=None
        self.stop_event=threading.Event()
        self.note=note or (lambda name:None)

    def start(self):
        self.thread=threading.Thread(target=self.worker,name='camera-jpeg',daemon=True)
        self.thread.start()

    def set_enabled(self, enabled):
        with self.condition:
            self.enabled=enabled;self.generation+=1
            self.pending=self.jpeg=None
            self.received_wall=None;self.error=None
            self.condition.notify_all()
        return self.snapshot()

    def receive(self, msg):
        self.note('camera')
        with self.condition:
            if self.enabled:
                self.pending=(msg,time.monotonic(),self.generation)
                self.condition.notify()

    def snapshot(self):
        with self.condition:
            return dict(enabled=self.enabled,frame_available=self.jpeg is not None,
                        age_wall_s=None if self.received_wall is None else time.monotonic()-self.received_wall,
                        width=self.width,height=self.height,encode_ms=self.processing_ms,error=self.error)

    def frame(self):
        with self.condition:
            return self.jpeg if self.enabled else None

    def worker(self):
        next_frame=0
        while not self.stop_event.is_set():
            with self.condition:
                self.condition.wait_for(lambda:self.pending is not None or self.stop_event.is_set(),timeout=.5)
                if self.stop_event.is_set():break
                item=self.pending;self.pending=None
            if item is None:continue
            remaining=next_frame-time.monotonic()
            if remaining>0 and self.stop_event.wait(remaining):break
            # Take the newest queued frame after throttling; never build an image backlog.
            with self.condition:
                if self.pending is not None:item=self.pending;self.pending=None
            msg,received,generation=item
            try:
                start=time.monotonic();jpeg,size=encode_image(msg)
                duration=(time.monotonic()-start)*1000
                with self.condition:
                    if self.enabled and generation==self.generation:
                        self.jpeg=jpeg;self.width,self.height=size
                        self.received_wall=received;self.processing_ms=duration;self.error=None
                        self.note('camera_jpeg')
            except Exception as exc:
                with self.condition:
                    if generation==self.generation:self.error=str(exc)
            next_frame=time.monotonic()+.2 # at most 5 JPEGs per wall second

    def stop(self):
        self.stop_event.set()
        with self.condition:self.condition.notify_all()
        if self.thread:self.thread.join(timeout=5)
