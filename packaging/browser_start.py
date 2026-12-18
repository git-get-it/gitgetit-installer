"""Browser fallback for systems where Electron cannot create a desktop window."""
import os
from pathlib import Path
import socket
import threading
import time
import webbrowser
import urllib.request

resources = Path(__file__).resolve().parents[1]
os.environ.setdefault("GITHUB_CLIENT_ID", (resources/"client-id").read_text().strip())

import uvicorn
from fastapi.staticfiles import StaticFiles
from desktop import app

app.mount("/ui", StaticFiles(directory=resources/"app/dist", html=True))


def launch(origin):
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    for _ in range(30):
        try:
            with opener.open(origin+"/health",timeout=1) as response:
                if response.status == 200:
                    print("GitGetIt is ready at", origin+"/ui/",flush=True)
                    if not os.getenv("GITGETIT_TEST_ONLY"):
                        webbrowser.open(origin+"/ui/")
                    return
        except OSError:
            time.sleep(.25)


with socket.socket() as listener:
    listener.bind(("127.0.0.1",0))
    listener.listen()
    url = "http://127.0.0.1:"+str(listener.getsockname()[1])
    threading.Thread(target=launch,args=(url,),daemon=True).start()
    uvicorn.Server(uvicorn.Config(app,access_log=False,ws="none")).run(sockets=[listener])
