"""One non-interactive Antigravity ACP turn with inline, caller-validated images."""
import base64
import json
import os
import selectors
import subprocess
import time

_MODELS = ('gemini-4-neon-low', 'claude-opus-5-5-low')
_TIMEOUT = 185
_MAX_LINE = 1024 * 1024


class _Failure(Exception):
    """Only static, user-facing messages belong here."""


def _image(data):
    if isinstance(data, bytes) and data.startswith(b'\x89PNG\r\n\x1a\n'):
        mime = 'image/png'
    elif isinstance(data, bytes) and data.startswith(b'\xff\xd8\xff'):
        mime = 'image/jpeg'
    else:
        raise _Failure('会议仅支持 PNG 或 JPEG 图片')
    return dict(type='image', mimeType=mime, data=base64.b64encode(data).decode('ascii'))


class _ACP:
    def __init__(self, proc, poll, deadline, model):
        self.reader, self.writer = proc.stdout, proc.stdin
        self.poll, self.deadline, self.model = poll, deadline, model
        self.session = None
        self.pending = bytearray()
        self.reply = []
        self.length = 0
        if os.name=='nt':
            import queue,threading
            self.blocks=queue.Queue(maxsize=64)
            self.stop=threading.Event()
            def drain():
                while not self.stop.is_set():
                    try:chunk=self.reader.read(65536)
                    except (ValueError,OSError):chunk=b''
                    while not self.stop.is_set():
                        try:self.blocks.put(chunk,timeout=.25);break
                        except queue.Full:pass
                    if not chunk:return
            threading.Thread(target=drain,daemon=True).start()
            return
        for stream in (self.reader, self.writer):
            os.set_blocking(stream.fileno(), False)
        self.poll.register(self.reader, selectors.EVENT_READ)

    def _wait(self):
        remaining = self.deadline - time.monotonic()
        if os.name=='nt':
            from queue import Empty
            try:data=self.blocks.get(timeout=max(0,remaining))
            except Empty:raise TimeoutError
            if not data:raise EOFError
            self.pending.extend(data)
            return False
        if remaining <= 0 or not (events := self.poll.select(remaining)):
            raise TimeoutError
        writable = False
        for key, _ in events:
            if key.fileobj is self.writer:
                writable = True
                continue
            data = os.read(self.reader.fileno(), 65536)
            if not data:
                raise EOFError
            self.pending.extend(data)
            if len(self.pending) > 4 * _MAX_LINE:
                raise _Failure('会议响应过大，已停止')
        return writable

    def send(self, **msg):
        # The encoded image can exceed pipe capacity. Drain notifications
        # while writing and keep the same deadline for both directions.
        data = memoryview((json.dumps(dict(jsonrpc='2.0', **msg), ensure_ascii=False) + '\n').encode())
        if os.name=='nt':
            import threading
            done=threading.Event()
            failed=[]
            def write_all(buf):
                try:
                    while buf:
                        n=self.writer.write(buf[:65536])
                        if not n:raise EOFError
                        buf=buf[n:]
                except (EOFError,OSError,ValueError):failed.append(True)
                finally:done.set()
            threading.Thread(target=write_all,args=(data,),daemon=True).start()
            if not done.wait(max(0,self.deadline-time.monotonic())):raise TimeoutError
            if failed:raise EOFError
            return
        self.poll.register(self.writer, selectors.EVENT_WRITE)
        try:
            while data:
                if self._wait():
                    n = os.write(self.writer.fileno(), data[:65536])
                    if not n:
                        raise EOFError
                    data = data[n:]
        finally:
            self.poll.unregister(self.writer)

    def read(self):
        while True:
            if time.monotonic() >= self.deadline:
                raise TimeoutError
            end = self.pending.find(b'\n')
            if (end if end >= 0 else len(self.pending)) > _MAX_LINE:
                raise _Failure('会议响应过大，已停止')
            if end >= 0:
                line = self.pending[:end]
                del self.pending[:end+1]
                if line.strip():
                    return json.loads(line)
            else:
                self._wait()

    def call(self, number, method, **params):
        self.send(id=number, method=method, params=params)
        while True:
            msg = self.read()
            if 'method' in msg:
                kind = msg['method']
                if 'id' in msg:
                    if kind == 'session/request_permission':
                        self.send(id=msg['id'], result={'outcome': {'outcome': 'cancelled'}})
                    else:
                        self.send(id=msg['id'], error={'code': -32601, 'message': 'unsupported'})
                    raise _Failure('已拒绝会议中的工具或权限请求')
                event = msg.get('params', {})
                if kind != 'session/update' or not self.session or event.get('sessionId') != self.session:
                    continue
                update = event['update']
                action = update.get('sessionUpdate')
                if action in ('tool_call', 'tool_call_update'):
                    raise _Failure('会议不允许调用工具，已停止')
                if action == 'current_model_update' and update.get('currentModelId') != self.model:
                    raise _Failure('会议模型发生变化，已停止')
                if number == 5 and action == 'agent_message_chunk':
                    part = update.get('content', {})
                    if part.get('type') == 'text':
                        self.length += len(part['text'])
                        if self.length > 65536:
                            raise _Failure('会议回复过长，已停止')
                        self.reply.append(part['text'])
            elif msg.get('id') == number:
                if 'error' in msg or 'result' not in msg:
                    raise _Failure('Antigravity 未完成看图请求，请检查模型与订阅')
                return msg['result'] or {}


def ask_images(model, prompt, images, env, wd):
    """Return only the assistant's text. Never retry, print, or save a session."""
    deadline = time.monotonic() + _TIMEOUT
    proc = None
    try:
        if model not in _MODELS or not isinstance(prompt, str) or not prompt.strip() or not images:
            raise _Failure('请检查会议模型、议题和图片')
        parts = [dict(type='text', text=prompt)] + [_image(data) for data in images]
        cmd=['agy','acp','--include-default-customizations=false','--disable-telemetry','--sandbox']
        if os.name=='nt':
            import winhost
            cmd=winhost.command(cmd)
        proc = subprocess.Popen(
            cmd,
            env=env, cwd=wd, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL, bufsize=0)
        with selectors.DefaultSelector() as poll:
            acp = _ACP(proc, poll, deadline, model)
            info = acp.call(1, 'initialize', protocolVersion=1, clientCapabilities={},
                            clientInfo={'name': 'yuliang-meeting', 'version': '1.0'})
            if info.get('agentCapabilities', {}).get('promptCapabilities', {}).get('image') is not True:
                raise _Failure('当前 Antigravity 不支持会议附图')
            session = acp.call(2, 'session/new', cwd=wd, mcpServers=[])
            sid = session['sessionId']
            if not isinstance(sid, str) or not sid:
                raise _Failure('未能建立看图会话')
            acp.session = sid
            models = session.get('models', {}).get('availableModels', [])
            if not any(m.get('modelId') == model for m in models):
                raise _Failure('指定的会议模型不可用')
            acp.call(3, 'session/set_model', sessionId=sid, modelId=model)
            acp.call(4, 'session/set_mode', sessionId=sid, modeId='plan')
            result = acp.call(5, 'session/prompt', sessionId=sid, prompt=parts)
            answer = ''.join(acp.reply).strip()
            if result.get('stopReason') != 'end_turn' or not answer:
                raise _Failure('会议看图未收到完整回复')
            return answer
    except _Failure as exc:
        raise ValueError(str(exc)) from None
    except TimeoutError:
        raise ValueError('会议看图超时，未重试') from None
    except Exception:
        raise ValueError('会议看图连接失败，请检查 Antigravity') from None
    finally:
        if 'acp' in locals() and hasattr(acp,'stop'):acp.stop.set()
        if proc is not None:
            proc.stdin.close()
            proc.stdout.close()
            try:
                proc.wait(timeout=2)
            except subprocess.TimeoutExpired:
                proc.terminate()
                try:
                    proc.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait(timeout=2)
