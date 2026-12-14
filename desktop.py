"""Native Windows desktop shell; conversion engines stay in isolated workers."""
import sys, threading, os, subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'.deps'))
from app import settings, history, operations, startup
from app.server import Handler, ThreadingHTTPServer, jobs, LOCK, stop_process, JOBS, shutdown_jobs
from app.desktop_appearance import apply_caption
from app.i18n import language, translate
from app.desktop_restore import DesktopRestore,publish_session,remove_session
from urllib.parse import urlsplit

class DesktopHandler(Handler):
    def do_POST(self):
        if urlsplit(self.path).path!='/api/window/restore':return super().do_POST()
        if not self.headers_ok(True):return
        try:
            self.body_json()
            if self.server.restore.request():return self.send_json({'ok':True})
        except Exception:pass
        return self.error(503,'الواجهة ما زالت تفتح. حاول مرة ثانية.')
class DesktopAPI:
    _window = None

    def get_settings(self):
        startup.migrate()
        return settings.load() | startup.state()
    def set_language(self, locale):
        try:
            return {'ok': True, 'language': settings.set_language(locale)['language']}
        except (OSError, ValueError) as exc:
            return {'ok': False, 'error': translate(str(exc), language())}

    def get_appearance(self):
        theme = settings.load()['theme']
        return {'theme': theme}

    def set_theme(self, theme):
        try:
            theme = settings.set_theme(theme)['theme']
            if self._window is not None:apply_caption(self._window, theme)
            return {'ok': True, 'theme': theme}
        except Exception as exc:
            return {'ok': False, 'error': translate(str(exc), language())}
    def choose_output_folder(self):
        import webview
        chosen=self._window.create_file_dialog(webview.FileDialog.FOLDER)
        return str(chosen[0]) if chosen else None
    def save_settings(self,directory,wheel_shortcut=None,startup_enabled=None,motion=None):
        try:
            if startup_enabled is not None and type(startup_enabled) is not bool:raise ValueError('اختيار بدء التشغيل غير صالح.')
            values=settings.save(directory,wheel_shortcut,motion)
            if startup_enabled is not None:startup.set_enabled(startup_enabled)
            return {'ok':True,'settings':values | startup.state()}
        except Exception as exc:return {'ok':False,'error':translate(str(exc), language())}
    def open_startup_settings(self):
        try:
            if os.name!='nt':raise OSError('هذه الإعدادات متاحة على Windows فقط.')
            os.startfile('ms-settings:startupapps');return {'ok':True}
        except Exception as exc:return {'ok':False,'error':translate(str(exc), language())}
    def open_history_result(self,identifier,index):
        try:
            os.startfile(history.result_path(identifier,index));return {'ok':True}
        except Exception as exc:return {'ok':False,'error':translate(str(exc), language())}
    def open_operation_result(self,identifier,index):
        try:
            os.startfile(history.result_path(identifier,index,from_operations=True));return {'ok':True}
        except Exception as exc:return {'ok':False,'error':translate(str(exc), language())}
    def open_output_folder(self):
        folder=Path(settings.load()['outputDirectory']);folder.mkdir(parents=True,exist_ok=True);os.startfile(folder)
def main():
    import webview
    if os.name=='nt':
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID('Muhawwil.Desktop')
    server=ThreadingHTTPServer(('127.0.0.1',0),DesktopHandler);server.daemon_threads=True
    history.import_previous_jobs(JOBS)
    operations.import_previous_jobs(JOBS)
    api=DesktopAPI()
    window=webview.create_window('مُحوّل',f'http://127.0.0.1:{server.server_port}',js_api=api,width=1180,height=820,min_size=(1000,700),text_select=True)
    api._window=window
    window.events.shown += lambda: apply_caption(window, settings.load()['theme'])
    server.restore=DesktopRestore(window);window.events.shown+=server.restore.attach
    threading.Thread(target=server.serve_forever,daemon=True).start()
    from app.server import TOKEN
    publish_session(server.server_port,TOKEN)
    try:webview.start(gui='edgechromium',private_mode=False,storage_path=str(ROOT/'.runtime'/'webview'),icon=str(ROOT/'public'/'Muhawwil.ico'))
    finally:
        remove_session()
        server.shutdown();server.server_close()
        shutdown_jobs()
if __name__=='__main__':
    if os.name=='nt' and '--ui-only' not in sys.argv:
        from app.desktop_wheel import main as background_main
        if '--background' not in sys.argv:sys.argv.append('--open-ui')
        background_main()
    else:main()
