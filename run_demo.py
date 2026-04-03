import os
import subprocess
import time

def run(cmd):
    print(f"Running: {cmd}")
    subprocess.run(cmd, shell=True, check=True)

print("1) SETUP DOCKER")
run("docker-compose down -v")
run("docker-compose up --build -d")

print("Waiting for DB to become healthy...")
time.sleep(15)

print("3) MIGRATIONS")
run("docker-compose exec api alembic upgrade head")

print("4) SEEDING")
res = subprocess.run("docker-compose exec api python app/seed.py", shell=True, capture_output=True, text=True)
output = res.stdout
print("Seed output:", output)

seed_line = next((line for line in output.split('\n') if "SEEDED:" in line), None)
if seed_line:
    parts = seed_line.split(':')[1].split(',')
    b_id, u_id, a_key = parts[0], parts[1], parts[2]
else:
    b_id, u_id, a_key = "placeholder", "placeholder", "placeholder"

print("5) GENERATE HTML")
html_code = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <title>SaaS Demo</title>
    <style>
        body {{ font-family: sans-serif; background: #0f172a; color: #fff; padding: 20px; }}
        .box {{ max-width: 600px; margin: 0 auto; background: #1e293b; padding: 20px; border-radius: 8px; }}
        input, button {{ padding: 10px; border-radius: 4px; border: none; }}
        input {{ width: 70%; }}
        button {{ cursor: pointer; background: #3b82f6; color: white; }}
        button:hover {{ background: #2563eb; }}
        .msg {{ padding: 10px; margin-top: 10px; border-left: 4px solid #3b82f6; background: rgba(255,255,255,0.05); }}
    </style>
</head>
<body>
    <div class="box">
        <h2>AI Chat Demo</h2>
        <button id="loginBtn" onclick="login()">1. Auto Login</button>
        <button id="convBtn" onclick="createConv()" disabled>2. Create Conversation</button>
        <div id="status"></div>
        <hr/>
        <div id="chat-window"></div>
        <br/>
        <input type="text" id="msg" placeholder="Type message..." value="Hello from demo user">
        <button onclick="sendMsg()">Send (Worker)</button>
        <button onclick="streamMsg()">Stream (SSE)</button>
    </div>

    <script>
        const API_URL = "http://localhost:8000/api/v1";
        let token = "";
        let convId = "";
        const businessId = "{b_id}";
        const userId = "{u_id}";
        const apiKey = "{a_key}";

        async function login() {{
            const res = await fetch(API_URL + "/auth/login", {{
                method: "POST",
                headers: {{ "Content-Type": "application/x-www-form-urlencoded" }},
                body: "username=admin@demo.com&password=AdminUser123!"
            }});
            const data = await res.json();
            token = data.access_token;
            document.getElementById("status").innerText = "Logged in!";
            document.getElementById("loginBtn").disabled = true;
            document.getElementById("convBtn").disabled = false;
        }}

        async function createConv() {{
            const res = await fetch(API_URL + "/chat/conversations", {{
                method: "POST",
                headers: {{
                    "Authorization": "Bearer " + token,
                    "X-API-Key": apiKey,
                    "Content-Type": "application/json"
                }},
                body: JSON.stringify({{ business_id: businessId, user_id: userId, title: "Demo" }})
            }});
            const data = await res.json();
            convId = data.id;
            document.getElementById("status").innerText = "Conversation created: " + convId;
            document.getElementById("convBtn").disabled = true;
        }}

        async function sendMsg() {{
            const input = document.getElementById("msg").value;
            document.getElementById("chat-window").innerHTML += `<div class="msg"><b>You:</b> ${{input}}</div>`;
            await fetch(API_URL + "/chat/conversations/" + convId + "/messages", {{
                method: "POST",
                headers: {{
                    "Authorization": "Bearer " + token,
                    "X-API-Key": apiKey,
                    "Content-Type": "application/json"
                }},
                body: JSON.stringify({{ content: input }})
            }});
            document.getElementById("chat-window").innerHTML += `<div class="msg"><b>System:</b> Message queued to worker. Check backend logs.</div>`;
        }}

        async function streamMsg() {{
            const input = document.getElementById("msg").value;
            const chat = document.getElementById("chat-window");
            chat.innerHTML += `<div class="msg"><b>You:</b> ${{input}}</div>`;
            
            const botDiv = document.createElement("div");
            botDiv.className = "msg";
            botDiv.innerHTML = "<b>Bot:</b> ";
            chat.appendChild(botDiv);

            const res = await fetch(API_URL + "/chat/conversations/" + convId + "/stream", {{
                method: "POST",
                headers: {{
                    "Authorization": "Bearer " + token,
                    "X-API-Key": apiKey,
                    "Content-Type": "application/json"
                }},
                body: JSON.stringify({{ content: input }})
            }});

            const reader = res.body.getReader();
            const decoder = new TextDecoder();
            while (true) {{
                const {{done, value}} = await reader.read();
                if (done) {{
                    botDiv.innerHTML += "<br/><i>[DONE]</i>";
                    break;
                }}
                botDiv.innerHTML += decoder.decode(value).replace(/\\n/g, '<br/>');
            }}
        }}
    </script>
</body>
</html>
"""

os.makedirs("frontend", exist_ok=True)
with open("frontend/index.html", "w") as f:
    f.write(html_code)

print("Starting HTTP Server on port 3000...")
subprocess.Popen(["python", "-m", "http.server", "3000", "--directory", "frontend"])
print("APP READY")
