#!/usr/bin/env python3
# Made by @Ericwasepic127

@property
def tools():
   class d:
      def __getattribute__(s, name):
        return globals().get(name)
      def __setattr__(s, n, v):
         globals()[n] = v
      def __delattr__(s, n):
         del globals()[n]
   return d()

import httpx, json, asyncio, platformdirs, os, threading as t, uuid, time, datetime, inspect, traceback, tempfile, sys, multiprocessing, shutil, subprocess, pathlib, requests

try:
    RUNTIMEDIR = platformdirs.user_runtime_dir("TermiAI", ensure_exists=True)
except (OSError, PermissionError):
    RUNTIMEDIR = os.path.join(tempfile.gettempdir(), "TermiAI")
    os.makedirs(RUNTIMEDIR, exist_ok=True)

CONFIGS = platformdirs.user_config_dir("TermiAI")
DATA = platformdirs.user_data_dir("TermiAI")
JOIN = os.path.join
LIST = os.listdir
llamapath = shutil.which("llama")
lsm = shutil.which("lsm")
CHATS = JOIN(CONFIGS, "chat.json")
APPCONFIG = None
CHATJSON = None
URL = None
BASEAIURL = "https://ai-proxy-%s.onrender.com/"
VERBOSE = False
ping_runs = False
alock = asyncio.Lock()
THERROR = """<!doctype html>
<html lang=en>
<title>429 Too Many Requests</title>
<h1>Too Many Requests</h1>
<p>{&#34;error&#34;: {&#34;message&#34;: &#34;Too many requests!&#34;}}</p>"""

os.makedirs(CONFIGS, exist_ok=True)
os.makedirs(DATA, exist_ok=True)

LOCKPATH = os.path.join(RUNTIMEDIR, ".lockfile")
_lock_fd = open(LOCKPATH, "w+")
_lock_info = open(LOCKPATH + ".info", "w+")
[x.read() for x in (_lock_fd, _lock_info)]

def acquire_lock(fd):
    if sys.platform == "win32":
        import msvcrt
        fd.seek(0)
        msvcrt.locking(fd.fileno(), msvcrt.LK_NBLCK, 1)
    else:
        import fcntl
        fcntl.flock(fd.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)

try:
    acquire_lock(_lock_fd)
    _lock_fd.write(f"pid={os.getpid()} time={int(time.time())}\n")
    _lock_fd.flush()
    _lock_info.write(f"pid={os.getpid()} time={int(time.time())}\n")
    _lock_info.flush()
    _lock_info.close()
except (BlockingIOError, OSError):
    print("[ERROR]: TermiAI is already running!")
    print("[INFO]: Lock details shown below")
    print("[INFO]:", _lock_info.read() or _lock_fd.read() or "Unable to get info")
    print("[WARNING]: If TermiAI is not running but this error continues, try removing %s file\nHighly not recommended step" % LOCKPATH)
    sys.exit(1)
except SystemExit:
    raise
except:
    pass

class HandleError:
    def __init__(self):
        self.cleanup()
    def cleanup(self):
        self.error_occured = False
        self.error = (None, None, None)
        self.raise_error = False
        self.error_simple = None
    def __enter__(self):
        return self
    def __exit__(self, exc_type, exc_obj, exc_trace):
        self.error = (exc_type,exc_obj,exc_trace)
        self.error_occured = all((exc_type,exc_obj,exc_trace))
        if not self.error_occured:
            return
        name = getattr(exc_type, "__name__", "Exception")
        has = "".join(getattr(exc_obj, "args", ())).replace("\n", " ").strip().rstrip()
        if has:
            self.error_simple = f"{name}: {has}"
        else:
            self.error_simple = name
        return not self.raise_error

def verbose_err(*a):
    if VERBOSE and all(a):
        traceback.print_exception(*a)

async def download_file(url, save_path, progress_obj=None):
    async with httpx.AsyncClient() as client:
        async with client.stream("GET", url, follow_redirects=True) as response:
            response.raise_for_status()
            downloaded_bytes = 0
            file_size = int(response.headers.get("Content-Length", 0))
            with open(save_path, "wb") as file:
                async for chunk in response.aiter_bytes(chunk_size=8192):
                    file.write(chunk)
                    downloaded_bytes += len(chunk)
                    if isinstance(progress_obj, Object):
                        progress_obj.set({"down": downloaded_bytes, "tot": file_size})

async def download_file_old(url, save_path, progress_obj=None):
    async with httpx.AsyncClient() as client:
        async with client.stream("GET", url, follow_redirects=True) as response:
            response.raise_for_status()
            downloaded_bytes = 0
            file_size = round(int(response.headers.get("Content-Length")))
            with open(save_path, "wb") as file:
                async for chunk in response.aiter_bytes(chunk_size=8192):
                    file.write(chunk)
                    downloaded_bytes += len(chunk)
                    if isinstance(progress_obj, Object):
                        progress_obj.set({"down": downloaded_bytes, "tot": file_size})
                        yield

def unerror(is_sync=True, onerror=verbose_err):
    """
     Reccomended wrapper for tool call functions
     Useful, does give error simplified (like Exception: testerror)
     Does not raises error
     Gives error's info to onerror function
    """
    def syncwrap(f):
        def wrapper(*a, **k):
            handle = HandleError()
            with handle:
                r = f(*a, **k)
            if handle.error_occured:
                r = handle.error_simple
                err = handle.error
                handle.cleanup()
                if callable(onerror):
                    with handle:
                        onerror(*err)
            return r
        return wrapper
    def asyncwrap(f):
        async def wrapper(*a, **k):
            handle = HandleError()
            with handle:
                r = await f(*a, **k)
            if handle.error_occured:
                r = handle.error_simple
                err = handle.error
                handle.cleanup()
                if callable(onerror):
                    with handle:
                        onerror(*err)
            return r
        return wrapper
    if callable(is_sync):
        return syncwrap(is_sync)
    return syncwrap if is_sync else asyncwrap

def swrap(f):
    def a(*a, **k):
        res = f(*a, **k)
        if VERBOSE and res:
            try:
                print("---", f.__name__, "---")
                print(a, k)
                print(res, repr(res), dir(res), type(res))
            except:
                ...
        return res
    return a

def awrap(f):
    async def a(*a, **k):
        res = await f(*a, **k)
        if VERBOSE and res:
            try:
                print("---", f.__name__, "---")
                print(a, k)
                print(res, repr(res), dir(res), type(res))
            except:
                ...
        return res
    return a

import zipfile

@swrap
def export_backup(zip_path: str):
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for folder, prefix in [(CONFIGS, "configs"), (DATA, "data")]:
            if os.path.exists(folder):
                for fname in os.listdir(folder):
                    fpath = JOIN(folder, fname)
                    if os.path.isfile(fpath):
                        zf.write(fpath, arcname=f"{prefix}/{fname}")

@swrap
def import_backup(zip_path: str):
    with zipfile.ZipFile(zip_path, "r") as zf:
        for member in zf.namelist():
            if member.endswith("/") or ".." in member:
                continue
            if member.startswith("configs/"):
                target = JOIN(CONFIGS, os.path.basename(member))
            elif member.startswith("data/"):
                target = JOIN(DATA, os.path.basename(member))
            else:
                continue
            with zf.open(member) as src, open(target, "wb") as dst:
                dst.write(src.read())
    CHATJSON.reload()
    APPCONFIG.reload()

@awrap
@unerror(False)
async def grab(url=None, method="GET", follow_redirects=True, **kwargs):
    async with httpx.AsyncClient() as client:
        return await getattr(client, method.lower())(url, follow_redirects=follow_redirects, **kwargs)

@awrap
@unerror(False)
async def ping(url=None):
    if url is not None:
        url = "https://%s-proxy-%s.onrender.com/" % url
    else:
        url = URL or BASEAIURL % "x"
    return await grab(url, timeout=75)

@awrap
@unerror(False)
async def loop():
    return await ping(), await ping(("search", "x"))

@awrap
@unerror(False)
async def run_command(command="", at="", cmd=""):
    try:
        process = await asyncio.create_subprocess_shell(
            command or cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            stdin=asyncio.subprocess.DEVNULL,
            cwd=at or None
        )
        stdout, stderr = await process.communicate()
        return {"stdout": stdout.decode("utf-8", errors="replace"), "stderr": stderr.decode("utf-8", errors="replace"), "returncode": process.returncode}
    except Exception as e:
        return {"stdout": "", "stderr": getattr(type(e), "__name__", "<Unknown error>") + ": " + str(e), "returncode": 1}

@swrap
def createChatName(default=None):
    val = str(uuid.uuid4())
    if CHATJSON is None:
        return val
    obj = JOIN(DATA, val + ".json")
    CHATJSON[val] = ["New Chat", time.time()]
    return val, LiveJson(obj, default_data=default)

@swrap
def loadChat(name):
    return LiveJson(JOIN(DATA, name))

def append_message(role, message, var, raw=False):
    var.append(message) if raw else var.append({"role": role, "content": message})

@awrap
async def post(data):
    async with httpx.AsyncClient(trust_env=False) as client:
        try:
            h = {"Content-Type": "application/json"}
            if KEY:
                h["Authorization"] = "Bearer " + KEY
            if MODEL:
                data["model"] = MODEL
                if VERBOSE:
                    print("[post]: MODEL:", MODEL)
            data["reasoning_effort"] = EFFORT or "none"
            r = await client.post(URL if URL.startswith(("http://", "https://")) else f"http://{URL}" or "https://ai-proxy-x.onrender.com/", content=json.dumps(data), headers=h, timeout=120, follow_redirects=True)
            m = r.json()
            if isinstance(m, list):
                try:
                    m = json.loads(m[0])
                except:
                    pass
        except json.JSONDecodeError as e:
            if VERBOSE:
                 print(r.text, "\nStatus code:", r.status_code)
            try:
                if ("<!doctype html>" in r.text  and "<html>" in r.text and r.status_code == 429 and "error" in r.text) or THERROR in r.text.strip().rstrip():
                    m = {"error": {"message": "Too many requests per minute. Please wait about 1 minute"}}
                else:
                    if "<!doctype html>" in r.text.lower()  and "<html>" in r.text and r.headers.get("content-type", "html") != "application/json" and not r.ok or "base64" in r.text.lower() or "render" in r.text.lower() or "waf" in r.text.lower():
                        m = {"error": {"message": "Some serverside problems, please try again later"}}
                    else:
                        m = {"error": {"message": "Decode Error (server did not sent what expected): " + r.text[:50]}}
            except (BaseException, Exception) as e:
                m = {"error": {"message": e.__class__.__name__ + ": " + str(e)}}
        except (BaseException, Exception) as e:
            m = {"error": {"message": e.__class__.__name__ + ": " + str(e)}}
    return m

@awrap
@unerror(False)
async def instantSearch(**kwargs):
    data = kwargs.get("q") or kwargs.get("query") or kwargs.get("prompt")
    if not data:
        return {"error": "No search query provided"}
    async with httpx.AsyncClient() as client:
        try:
            r = await client.get("https://api.duckduckgo.com/", headers={"Content-Type": "application/json"}, timeout=120, params={"format": "json", "q": data})
            m = r.json()
        except json.JSONDecodeError:
            m = {"error": "Decode failure on response JSON: " + r.text}
        except (BaseException, Exception) as e:
            m = {"error": e.__class__.__name__ + ": " + str(e)}
    return m

@awrap
@unerror(False)
async def search(noredirectinsta=False, **kwargs):
    if not APPCONFIG.get("searching"):
        return {"error": "User disabled searching in settings. Please tell them enable. Once they tell enabled, try call it again"}
    data = kwargs.get("q") or kwargs.get("query") or kwargs.get("prompt")
    count = int(kwargs.get("count", 5))
    if not data:
        return {"error": "No search query provided"}
    if INSTANTSEARCH and not noredirectinsta:
        return await instantSearch(q=data)
    async with httpx.AsyncClient() as client:
        try:
            r = await client.post("https://search-proxy-x.onrender.com/", content=json.dumps({"query": data, "contents": {"text": True},"freshness": "noLimit", "count": count}), headers={"Content-Type": "application/json"}, timeout=120)
            m = r.json()
        except json.JSONDecodeError:
            m = {"error": "Decode failure on response JSON: " + r.text}
        except (BaseException, Exception) as e:
            m = {"error": e.__class__.__name__ + ": " + str(e)}
    return m

async def deepsearch(**kwargs):
    return await search(**kwargs, noredirectinsta=True)

@swrap
def buildict(p, tools=None):
    m = []
    append_message("system", p, m)
    r = {"messages": m}
    if tools:
        r["tools"] = tools
        print(r)
    return r

def deleteChat(name):
    if name in CHATJSON or CHATJSON.get(name) is not None:
        del CHATJSON[name]
    file_path = JOIN(DATA, name + ".json")
    if os.path.exists(file_path):
        os.remove(file_path)

class LiveJson(dict):
    def __init__(self, file_path="data.json", default_data=None):
        self.file_path = file_path
        self.lock = t.Lock()
        
        initial_data = {}
        if os.path.exists(self.file_path):
            try:
                with open(self.file_path, "r") as f:
                    initial_data = json.load(f)
            except Exception:
                initial_data = default_data or {}
        else:
            initial_data = default_data or {}
            self._save_to_disk(initial_data)
            
        super().__init__(initial_data)

    def _save_to_disk(self, data):
        try:
            with open(self.file_path, "w") as f:
                json.dump(data, f, indent=4)
        except IOError:
            pass

    def __getitem__(self, key):
        with self.lock:
            return super().__getitem__(key)

    def __setitem__(self, key, value):
        with self.lock:
            super().__setitem__(key, value)
            current_state = dict(self.items())
            self._save_to_disk(current_state)

    def __delitem__(self, key):
        with self.lock:
            super().__delitem__(key)
            current_state = dict(self.items())
            self._save_to_disk(current_state)

    def update(self, other=None, **kwargs):
        with self.lock:
            if other is not None:
                if isinstance(other, dict):
                    for k, v in other.items():
                        if k in self and isinstance(self[k], dict) and isinstance(v, dict):
                            self[k].update(v)
                        else:
                            super().__setitem__(k, v)
                else:
                    super().update(other)
            if kwargs:
                super().update(kwargs)
                
            current_state = dict(self.items())
            self._save_to_disk(current_state)

    def reload(self):
        with self.lock:
            if os.path.exists(self.file_path):
                try:
                    with open(self.file_path, "r") as f:
                        data = json.load(f)
                        super().clear()
                        super().update(data)
                except Exception:
                    pass
    def clone(self):
        cloned = {}
        for name, item in self.items():
            cloned[name] = item
        return cloned

class MemJson(dict):
    def clone(self):
        return MemJson(self)

class Object:
    """Object designed to persist through accesses without global mess"""
    def __init__(self, saveobj=None, clear=None):
        self.obj = saveobj or clear
        self._cleared = clear
    def get(self):
        return getattr(self, "obj", None)
    def set(self, value):
        setattr(self, "obj", value)
    def clear(self):
        setattr(self, "obj", getattr(self, "_cleared", None))

class AsyncAI:
    def __init__(self, jsonobj: LiveJson, sysprompt):
        self.data = jsonobj
        self.post = post
        self.sysprompt = sysprompt
        self.maxLimit = APPCONFIG.get("maxToolLoop", 4)
        self.funcs = {}
        self.tools = []

    def removeTool(self, name):
        if name in self.funcs:
            self.tools = [t for t in self.tools if t["function"]["name"] != name]
            del self.funcs[name]

    def assignTool(self, asyncfunc, name, desc, params, needs=[]):
        build = {"type": "function","function": {"parameters": {"type": "object","required": []}}}
        build["function"]["name"] = name
        build["function"]["description"] = desc
        build["function"]["properties"] = params
        build["function"]["required"] = needs
        self.funcs[name] = asyncfunc
        self.tools.append(build)

    @awrap
    @unerror(False)
    async def send(self, m):
        currentLoop = 0
        dclon = {**self.data.clone(), "tools": self.tools} if self.tools else self.data.clone()
        clone = [{"role": "system", "content": self.sysprompt + "- User's local time: %s" % datetime.datetime.now().ctime()}] + dclon.get("messages", [])
        append_message("user", m, clone)
        dclon["messages"] = clone
        returned = await self.post(dclon)
        c = returned.get("choices")
        if not c:
            if (lsm or llamapath) and returned.get("error").get("message") == "Loading model" and returned.get("error").get("code") == 503:
                await asyncio.sleep(1.5)
                append_message("assistant", "local model not loaded resending", clone)
                self.data["messages"] = [c for c in clone if c.get("role") != "system"]
                return await self.send(m)
            append_message("assistant", returned.get("error").get("message"), clone)
            self.data["messages"] = [c for c in clone if c.get("role") != "system"]
            return returned.get("error").get("message")
        airesponse = c[0]["message"]
        append_message("", airesponse, clone, raw=True)
        tool = c[0].get("finish_reason", "stop")
        calls = airesponse.get("tool_calls", [])
        while tool != "stop" and self.maxLimit > currentLoop and calls:
            replica, coros = [], []
            for call in calls:
                fd = call.get("function")
                func = self.funcs.get(fd.get("name"))
                nm = fd.get("name")
                arg = json.loads(fd.get("arguments"))
                print(fd.get("name") + ":", arg) if VERBOSE else None
                coros.append(func(**arg))
                replica.append({"role": "tool", "tool_call_id": call.get("id")})
            for index, res in enumerate(await asyncio.gather(*coros)):
                replica[index]["content"] = res if isinstance(res, str) else (json.dumps(res) if isinstance(res, dict) else str(res))
            for x in replica:
                clone.append(x)
            dclon["messages"] = clone
            returned = await self.post(dclon)
            c = returned.get("choices")
            if not c:
                append_message("assistant", returned.get("error").get("message"), clone)
                self.data["messages"] = [c for c in clone if c.get("role") != "system"]
                return returned.get("error").get("message")
            airesponse = c[0]["message"]
            append_message("", airesponse, clone, raw=True)
            tool = c[0].get("finish_reason", "stop")
            calls = airesponse.get("tool_calls", [])
            currentLoop += 1
        if tool == "tool_calls":
            for call in calls:
                clone.append({"role": "tool", "tool_call_id": call.get("id"), "content": "Too much tool calls: try again in next request - you cannot run any tool calls because you exceeding tool limit per one message."})
            dclon["messages"] = clone
            returned = await post(dclon)
            c = returned.get("choices")
            if not c:
                append_message("assistant", returned.get("error").get("message"), clone)
                self.data["messages"] = [c for c in clone if c.get("role") != "system"]
                return returned.get("error").get("message")
            airesponse = c[0]["message"]
            append_message("", airesponse, clone, raw=True)
        self.data["messages"] = [c for c in clone if c.get("role") != "system"]
        return airesponse.get("content") or "AI empty response"

class LlamaServer:
    def __init__(self, modp, port=43210, threads=None):
        if not llamapath or not lsm:
            raise FileNotFoundError("llama executable not found")

        self.modp = Object(modp)
        self.errpath = None
        self.proc = None
        self.port = port or 43210
        self.th = str(
            threads or max(1, multiprocessing.cpu_count() - 2)
        )

    @swrap
    def _buildc(self):
        self.log("model path:", self.modp.get())
        self.log("port:", self.port)
        self.log("threads:", self.th)
        return [
            *([lsm] if lsm else [llamapath, "serve"]),
            "--model", self.modp.get(),
            "--port", str(self.port),
            "--ctx-size", "12288",
            "--threads", self.th,
            "-np", "1",
            "-fa", "on",
            "-ctk", "q8_0",
            "-ctv", "q8_0",
            "--jinja",
            "--temp", "0.6",
            "--top-p", "0.95",
            "--top-k", "20",
            "--min-p", "0.0",
            "--repeat-penalty", "1.0",
            "--presence-penalty", "0.0",
        ]

    @swrap
    def start(self):
        if self.proc and self.proc.poll() is None:
            self.log("process existed")
            return
        self.proc = subprocess.Popen(
            self._buildc(),
            stdout=subprocess.DEVNULL,
            stderr=self.errpath or subprocess.DEVNULL
        )
        time.sleep(2.3)
        self.log("process spawned")
    @property
    @swrap
    def running(self):
        return self.proc is not None and self.proc.poll() is None
    @property
    @swrap
    def healthcheck(self):
        #if (self.proc and self.proc.poll() is None) or not self.proc:
        #    return
        try:
            return requests.get(f"http://127.0.0.1:{self.port}/health").json()["status"] == "ok"
        except:
            return False
    def log(self, *v):
        if VERBOSE:
            print("[local_server_controller]:", *v)
    @property
    @swrap
    def wait_until_start(self):
        #if self.proc and self.proc.poll() is None:
        #    return False
        while 1:
            if self.healthcheck:
                break
            else:
                self.log("not started")
                time.sleep(.25)
        return self.healthcheck
    @swrap
    def stop(self):
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.proc.kill()
                self.proc.wait()
        self.log("stopped")
        self.proc = None

DEFAULTDATA = {
    "dark": False,
    "api": "x",
    "searching": True,
    "customUrl": "",
    "customUrlApiKey": "",
    "instantSearch": True,
    "maxToolLoop": 6,
    "customApi": False,
    "customModel": "",
    "customLocation": JOIN(pathlib.Path.home(), ".termimodel.gguf"),
    'localMod': False,
    "reasoning_effort": "none",
}

CHATJSON = LiveJson(CHATS)
APPCONFIG = LiveJson(JOIN(CONFIGS, "appcfg.json"), default_data=DEFAULTDATA)
URL = "http://127.0.0.1:43210/v1/chat/completions" if APPCONFIG.get('localMod') else (APPCONFIG.get("customUrl", BASEAIURL % "x") or BASEAIURL % "x" if APPCONFIG.get("customApi") else BASEAIURL % APPCONFIG.get("api", "x"))
KEY = APPCONFIG.get("customUrlApiKey") if APPCONFIG.get("customApi") else None
MODEL = APPCONFIG.get("customModel") if APPCONFIG.get("customApi") else ""
INSTANTSEARCH = APPCONFIG.get("instantSearch", True)
EFFORT = APPCONFIG.get("reasoning_effort")
if llamapath or lsm:
    LLAMAMOD = LlamaServer(APPCONFIG.get("customLocation"))

if __name__ == '__main__':
    VERBOSE = True
    asyncio.run(loop())
    asyncio.run(deepsearch(q="What is capital of france"))
    print(asyncio.run(post({"messages": [{"role": "user", "content": "Hi"}]})))
    aichat = AsyncAI(LiveJson("test.json"), "Helpful AI Assistant called TermiAI")
    aichat.assignTool(instantSearch, "ddgsearch", "Instant search API by duckduckgo, for quick lookups.", {"q": {"type": "string", "description": "Search query (no encode like test+example needed)"}}, ["q"])
    aichat.assignTool(deepsearch, "deepsearch", "Deep search API by LangSearch, for deep and unfindable questions.", {"q": {"type": "string", "description": "Search query (no encode like test+example needed)"}, "count": {"type": "integer", "description": "Total counts"}}, ["q"])
    #aichat.assignTool(get_current_time, "currentutctime", "Get latest time", {"local": {"type": "boolean", "description": "Only set to False if you think local time is wrong (mostly no, so use true)"}}, ["local"])
    aichat.assignTool(grab, "fetch", "Fetch things from given URL", {"url": {"type": "string", "description": "URL to fetch"}, "params": {"type": "object", "description": "Parameters"}}, ["url"])
    print(asyncio.run(aichat.send("Hi! Can you get my local time clock in UTC please? And then grab latest Github News by that clock so u can fetch absalute latest!")))
