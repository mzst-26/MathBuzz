#the exercise checker, sandbox.py runs this text with python -I -S -c in a fresh interpreter per test


#everything lives inside one function so student code cannot reach or replace the helpers through __main__
def harnessMain():
    import ast
    import builtins
    import json
    import operator
    import os
    import sys
    #rule 0: the attribute name belongs to python
    sys.dont_write_bytecode = True
    data = json.loads(sys.stdin.buffer.read().decode("utf-8"))
    nonce = data["nonce"]
    code = data["code"]
    body = data["body"]
    root = os.path.realpath(data["root"])
    readableList = []
    for path in data["readable"]:
        readableList.append(os.path.realpath(path))
    readableList.append(root)
    readable = tuple(readableList)
    #the result goes to a private copy of stdout, the student sees no stdin, stdout or stderr
    outFd = os.dup(1)
    nul = os.open(os.devnull, os.O_RDWR)
    os.dup2(nul, 0)
    os.dup2(nul, 1)
    os.dup2(nul, 2)

    #write the one result line with the nonce and leave, helpers are bound now and never looked up later
    def emit(ok, text, _w=os.write, _fd=outFd, _n=nonce, _x=os._exit):
        msg = (text or "")[:2000].encode("utf-8", "replace").hex()
        flag = "0"
        if ok is True:
            flag = "1"
        _w(_fd, ("\n" + _n + flag + ":" + msg + "\n").encode("ascii"))
        _x(0)

    scalarTypes = (int, float, complex, str, bytes, bool, type(None))
    seqTypes = (list, tuple, set, frozenset)

    def containsOp(a, b):
        return operator.contains(b, a)

    def notContainsOp(a, b):
        return not operator.contains(b, a)

    ops = {ast.Eq: operator.eq, ast.NotEq: operator.ne, ast.Lt: operator.lt, ast.LtE: operator.le,
           ast.Gt: operator.gt, ast.GtE: operator.ge, ast.Is: operator.is_, ast.IsNot: operator.is_not,
           ast.In: containsOp, ast.NotIn: notContainsOp}
    opNames = {}
    byName = {}
    for opType in ops:
        opNames[opType] = opType.__name__
        byName[opType.__name__] = ops[opType]

    #true for plain values made only of scalars, lists, tuples, sets and dicts
    def plain(x, depth=0, _t=type):
        kind = _t(x)
        if kind in scalarTypes:
            return True
        if depth > 40:
            return False
        if kind in seqTypes:
            for item in list(x)[:100000]:
                if not plain(item, depth + 1):
                    return False
            return True
        if kind is dict:
            for key, value in list(x.items())[:100000]:
                if not plain(key, depth + 1) or not plain(value, depth + 1):
                    return False
            return True
        return False

    #a truth value only from a real bool or a plain value
    def truth(v, _t=type):
        if _t(v) is bool:
            return v
        if plain(v):
            return bool(v)
        return False

    #a comparison that never trusts a custom object compared with a plain value
    def cmp(a, op, b, _t=type):
        if plain(a) != plain(b):
            return False
        return truth(byName[op](a, b))

    #assert tests are rewritten to call cmp and truth
    class Rewrite(ast.NodeTransformer):

        def rewriteTest(self, n):
            if isinstance(n, ast.BoolOp):
                values = []
                for value in n.values:
                    values.append(self.rewriteTest(value))
                return ast.copy_location(ast.BoolOp(op=n.op, values=values), n)
            if isinstance(n, ast.UnaryOp) and isinstance(n.op, ast.Not):
                return ast.copy_location(ast.UnaryOp(op=n.op, operand=self.rewriteTest(n.operand)), n)
            if isinstance(n, ast.Compare):
                parts = []
                left = n.left
                for i in range(len(n.ops)):
                    right = n.comparators[i]
                    args = [left, ast.Constant(opNames[type(n.ops[i])]), right]
                    parts.append(ast.Call(func=ast.Name("__la_cmp__", ast.Load()), args=args, keywords=[]))
                    left = right
                out = parts[0]
                if len(parts) > 1:
                    out = ast.BoolOp(op=ast.And(), values=parts)
                return ast.copy_location(out, n)
            call = ast.Call(func=ast.Name("__la_truth__", ast.Load()), args=[n], keywords=[])
            return ast.copy_location(call, n)

        #rule 0: NodeTransformer calls visit_ plus the node class name
        def visit_Assert(self, node):
            node.test = self.rewriteTest(node.test)
            return node

    try:
        tree = ast.fix_missing_locations(Rewrite().visit(ast.parse(body, "check", "exec")))
        testCode = compile(tree, "check", "exec")
        studentCode = compile(code, "your_code.py", "exec")
    except SyntaxError as e:
        emit(False, "Syntax error on line %s: %s" % (e.lineno, e.msg))
    cleanBuiltins = dict(builtins.__dict__)
    lines = body.splitlines()
    import random
    #the same random numbers for the solution, the starter and the student
    random.seed(0)

    blocked = frozenset(("os.system", "os.fork", "os.forkpty", "os.kill", "os.killpg", "os.chdir", "os.fchdir",
                         "os.chmod", "os.chown", "os.chflags", "os.lchflags", "os.utime", "os.setxattr",
                         "os.removexattr", "os.truncate", "os.link", "os.symlink", "os.putenv", "os.unsetenv",
                         "os.add_dll_directory", "subprocess.Popen", "socket.__new__", "socket.connect",
                         "socket.bind", "socket.getaddrinfo", "socket.sendto", "ctypes.dlopen", "ctypes.dlsym",
                         "ctypes.cdata", "ctypes.call_function", "webbrowser.open", "urllib.Request",
                         "http.client.connect", "pty.spawn", "sys.addaudithook", "sys._getframe",
                         "sys._current_frames", "sys.settrace", "sys.setprofile",
                         "shutil.rmtree", "shutil.copyfile", "shutil.move", "mmap.__new__", "sqlite3.connect",
                         "sqlite3.connect/handle", "sqlite3.enable_load_extension", "sqlite3.load_extension",
                         "code.__new__", "function.__new__", "os.posix_spawn", "os.spawn", "os.exec", "os.startfile"))
    prefixes = ("os.exec", "os.spawn", "os.posix_spawn", "gc.", "sys.monitoring", "sqlite3", "ctypes",
                "_posixsubprocess", "socket.", "subprocess", "winreg", "msvcrt")
    bannedModules = frozenset(("_posixsubprocess", "subprocess", "_ctypes", "ctypes", "mmap", "_socket", "socket",
                               "ssl", "_ssl", "sqlite3", "_sqlite3", "pty", "termios", "fcntl", "resource",
                               "_xxsubinterpreters", "_interpreters", "_interpqueues", "_interpchannels",
                               "multiprocessing", "_multiprocessing", "faulthandler", "_tracemalloc", "gc",
                               "_testcapi", "_testinternalcapi", "select", "selectors", "asyncio", "_asyncio",
                               "_winapi", "urllib", "http", "ftplib", "smtplib", "webbrowser", "pdb", "bdb"))
    frameAttrs = frozenset(("tb_frame", "gi_frame", "cr_frame", "ag_frame", "f_back", "f_locals", "f_globals",
                            "f_builtins"))
    writeFlags = os.O_WRONLY | os.O_RDWR | os.O_APPEND | os.O_CREAT | os.O_TRUNC
    pathEvents = ("os.mkdir", "os.rmdir", "os.remove", "os.rename", "os.listdir", "os.scandir", "open")

    #true when path p is one of the roots or inside one
    def inside(p, roots, _sep=os.sep):
        for r in roots:
            if p == r or p.startswith(r.rstrip(_sep) + _sep):
                return True
        return False

    #an open event, writes only in the work folder and reads only in the readable folders
    def checkOpen(args, _rp=os.path.realpath, _fs=os.fsdecode, _in=inside, _root=(root,), _read=readable,
                  _wf=writeFlags, _E=PermissionError, _str=str, _int=int, _list=list):
        values = (_list(args) + [None, None, 0])[:3]
        path = values[0]
        mode = values[1]
        flags = values[2]
        #os.open with dir_fd relative paths cannot be checked, so it is refused outright
        if mode is None:
            raise _E("os.open is not allowed in exercises")
        if path is None or isinstance(path, _int):
            return
        write = bool((flags or 0) & _wf)
        for c in "wax+":
            if c in _str(mode):
                write = True
        p = _rp(_fs(path))
        if write and not _in(p, _root):
            raise _E("exercises can only write files in their own folder")
        if not write and not _in(p, _read):
            raise _E("exercises can't read files outside their own folder")

    #a file system event other than open, paths only inside the work folder
    def checkPaths(event, args, _rp=os.path.realpath, _fs=os.fsdecode, _in=inside, _root=(root,), _read=readable,
                   _E=PermissionError, _str=str, _bytes=bytes):
        #os.remove and os.rmdir take path and dir_fd, the others two paths and then dir_fds
        firstFd = 2
        if event in ("os.remove", "os.rmdir"):
            firstFd = 1
        paths = []
        for a in args[:firstFd]:
            if isinstance(a, (_str, _bytes)):
                paths.append(a)
        fds = []
        for a in args[firstFd:]:
            if a not in (None, -1):
                fds.append(a)
        if event == "os.listdir" or event == "os.scandir":
            if not paths:
                return
            if not _in(_rp(_fs(paths[0])), _read):
                raise _E("exercises can't list folders outside their own folder")
            return
        allInside = True
        for p in paths:
            if not _in(_rp(_fs(p)), _root):
                allInside = False
        if fds or not paths or not allInside:
            raise _E("%s outside the exercise folder is not allowed" % event)

    #the audit hook, defence in depth that cannot be removed, every helper bound as a default
    def hook(event, args, _blocked=blocked, _pre=prefixes, _mods=bannedModules, _fa=frameAttrs, _pe=pathEvents,
             _open=checkOpen, _paths=checkPaths, _E=PermissionError, _str=str):
        if event in _blocked or event.startswith(_pre):
            raise _E("%s is not allowed in exercises" % event)
        if event == "import":
            if args and (args[0] in _mods or _str(args[0]).split(".")[0] in _mods):
                raise _E("importing %s is not allowed in exercises" % args[0])
            return
        if event == "object.__getattr__":
            if len(args) > 1 and args[1] in _fa:
                raise _E("inspecting frames is not allowed in exercises")
            return
        if event == "open":
            _open(args)
            return
        if event in _pe:
            _paths(event, args)

    #collects printed text up to 2000 characters
    class Cap:

        def __init__(self):
            self.parts = []
            self.n = 0

        def write(self, s):
            s = str(s)
            if self.n < 2000:
                self.parts.append(s[:2000 - self.n])
            self.n += len(s)
            return len(s)

        def flush(self):
            pass

        def text(self):
            out = "".join(self.parts)
            if self.n > 2000:
                out += " [output cut]"
            return out

    #the test line an assertion failed on
    def where(e):
        tb = e.__traceback__
        #the first frame below this function is the test itself
        if tb is not None:
            tb = tb.tb_next
        ln = None
        if tb is not None:
            ln = tb.tb_lineno
        if ln and 0 < ln <= len(lines):
            return lines[ln - 1].strip()
        return ""

    def describe(e):
        try:
            s = str(e)
        except BaseException:
            s = ""
        if s:
            return type(e).__name__ + ": " + s
        return type(e).__name__

    def printed(cap):
        if cap.n:
            return "\nPrinted: " + cap.text()
        return ""

    sys.addaudithook(hook)
    #no frame is ever handed to exercise code; without sys._getframe, namedtuple, enum and typing on python 3.11
    #fall back the way they do on platforms that lack it, instead of stopping on the PermissionError of the hook
    del sys._getframe
    cap = Cap()
    sys.stdout = cap
    sys.stderr = cap
    mod = {"__name__": "your_code", "__builtins__": builtins}
    try:
        exec(studentCode, mod)
    except BaseException as e:
        emit(False, "Your code stopped with " + describe(e) + printed(cap))
    env = dict(mod)
    env.update(__builtins__=cleanBuiltins, __name__="check", __la_cmp__=cmp, __la_truth__=truth)
    testCap = Cap()
    sys.stdout = testCap
    sys.stderr = testCap
    random.seed(0)
    try:
        exec(testCode, env)
    except AssertionError as e:
        s = describe(e)
        reason = where(e) or "assertion failed"
        if s.startswith("AssertionError: "):
            reason = s[len("AssertionError: "):]
        emit(False, "Failed: " + reason + printed(testCap))
    except BaseException as e:
        emit(False, describe(e) + printed(testCap))
    if testCap.n:
        emit(True, "Printed: " + testCap.text())
    emit(True, "")


if __name__ == "__main__":
    harnessMain()
