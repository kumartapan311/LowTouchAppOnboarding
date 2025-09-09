"""
onboarding_app_create_endpoint_simple.py

Full runnable Tkinter + requests script that:
- authenticates to Saviynt (/ECM/api/login)
- provides UI to create Security System, Connection, Endpoint, Job Trigger
- for createEndpoint it uses the canonical payload shape proven in Postman:
    { "endpointname": "...", "displayName": "...", "securitysystem": "<SYSTEM_NAME>", ... }
- prints DEBUG logs for each request/response so you can inspect server replies

Usage:
- Update TEMPLATE_DIR if needed (points to connectors_config.json location)
- Run the script, login, then use the REST Action buttons
"""

import tkinter as tk
from tkinter import messagebox, ttk
import requests, json, os, urllib3, time

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

# ----- CONFIG -----
TEMPLATE_DIR = r"C:\Users\tapan.sahu\Downloads\Connectiondetails"
CONFIG_FILE = os.path.join(TEMPLATE_DIR, "connectors_config.json")
PLACEHOLDER_SELECTION = "Select an app to generate the JSONs"

# ----- GLOBALS -----
token = None
base_url = None
username = None
password = None

# ----- Helpers -----
def load_template(file_name):
    with open(os.path.join(TEMPLATE_DIR, file_name), 'r', encoding='utf-8') as f:
        return f.read()

def save_output(app, content):
    os.makedirs("output", exist_ok=True)
    path = os.path.join("output", f"{app}_Onboarding.txt")
    with open(path, "w", encoding='utf-8') as f:
        f.write(content)
    messagebox.showinfo("Success 🎉", f"{app} onboarding file created:\n{path}")

def add_placeholder(entry, placeholder, is_password=False):
    entry.insert(0, placeholder)
    entry.config(fg="grey", show="")
    def on_focus_in(event):
        if entry.get() == placeholder:
            entry.delete(0, "end")
            entry.config(fg="black")
            if is_password:
                entry.config(show="*")
    def on_focus_out(event):
        if not entry.get():
            entry.insert(0, placeholder)
            entry.config(fg="grey", show="")
    entry.bind("<FocusIn>", on_focus_in)
    entry.bind("<FocusOut>", on_focus_out)

# ----- AUTH -----
def get_auth_token():
    global token
    url = f"{base_url}/ECM/api/login"
    headers = {"Content-Type": "application/json", "Accept": "application/json"}
    payload = {"username": username, "password": password}
    try:
        resp = requests.post(url, json=payload, headers=headers, verify=False, timeout=30)
        print(f"DEBUG: Login status: {resp.status_code}, body: {resp.text}")
        if resp.status_code == 200:
            data = resp.json()
            token = data.get("access_token") or data.get("token") or data.get("Token")
            if token:
                return token
            else:
                messagebox.showerror("Login Failed", "No access_token found in response.")
                return None
        else:
            messagebox.showerror("Login Failed", f"{resp.status_code}: {resp.text}")
            return None
    except Exception as e:
        messagebox.showerror("Login Error", str(e))
        return None

def ensure_token():
    global token
    if not token:
        return get_auth_token()
    return token

# HTTP wrappers
def api_call_json(path, payload, obj_name, method="post", params=None):
    global token
    token = ensure_token()
    if not token:
        return None
    headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json", "Accept": "application/json"}
    url = f"{base_url}{path}"
    try:
        if method.lower() == "get":
            resp = requests.get(url, headers=headers, params=params, verify=False, timeout=30)
        else:
            if payload is None:
                resp = requests.post(url, headers=headers, verify=False, timeout=30)
            else:
                resp = requests.post(url, json=payload, headers=headers, verify=False, timeout=30)
        # refresh once on 401
        if resp.status_code == 401:
            token = get_auth_token()
            if not token:
                return resp
            headers["Authorization"] = f"Bearer {token}"
            if method.lower() == "get":
                resp = requests.get(url, headers=headers, params=params, verify=False, timeout=30)
            else:
                if payload is None:
                    resp = requests.post(url, headers=headers, verify=False, timeout=30)
                else:
                    resp = requests.post(url, json=payload, headers=headers, verify=False, timeout=30)
        return resp
    except Exception as e:
        messagebox.showerror(f"{obj_name} Error", str(e))
        return None

def api_call_form(path, payload, obj_name):
    global token
    token = ensure_token()
    if not token:
        return None
    headers = {"Authorization": f"Bearer {token}", "Accept": "application/json", "Content-Type": "application/x-www-form-urlencoded"}
    url = f"{base_url}{path}"
    try:
        resp = requests.post(url, data=payload, headers=headers, verify=False, timeout=30)
        if resp.status_code == 401:
            token = get_auth_token()
            headers["Authorization"] = f"Bearer {token}"
            resp = requests.post(url, data=payload, headers=headers, verify=False, timeout=30)
        return resp
    except Exception as e:
        messagebox.showerror(f"{obj_name} Error", str(e))
        return None

def show_response(obj, resp):
    if not resp:
        messagebox.showerror(obj, "No response returned (network/error).")
        return
    # pretty print JSON if possible
    try:
        pretty = json.dumps(resp.json(), indent=2)
    except Exception:
        pretty = resp.text
    if resp.status_code in (200, 201):
        messagebox.showinfo(f"{obj} Success ✅", pretty)
    else:
        messagebox.showerror(f"{obj} Failed ❌", f"Status {resp.status_code}\n{pretty}")

# ----- Optional: helper to list security systems (simple) -----
def list_security_systems():
    resp = api_call_json("/ECM/api/v5/getSecuritySystems", None, "ListSecuritySystems", method="get")
    if not resp:
        return
    print("DEBUG: getSecuritySystems status:", resp.status_code)
    try:
        data = resp.json()
    except Exception:
        messagebox.showerror("Systems", f"Could not parse response:\n{resp.text}")
        return

    # try to extract any list in the response
    systems = []
    if isinstance(data, list):
        systems = data
    elif isinstance(data, dict):
        for k in data:
            if isinstance(data[k], list):
                systems = data[k]
                break
        if not systems and any(isinstance(v, (str, int)) for v in data.values()):
            # fallback: single object
            systems = [data]

    display = []
    for s in systems:
        if isinstance(s, dict):
            name = s.get("systemname") or s.get("systemName") or s.get("displayName") or s.get("displayname") or str(s)
            display.append(name)
        else:
            display.append(str(s))
    if not display:
        messagebox.showinfo("Systems", "No security systems found or response shape unexpected. See DEBUG logs.")
    else:
        messagebox.showinfo("Security Systems", "\n".join(display))

# ----- API HANDLERS -----
def create_security_system():
    sysname = rest_entries["systemName"].get().strip()
    if not sysname:
        messagebox.showerror("Input required", "Enter Security System Name first.")
        return
    payload_json = {
        "systemName": sysname,
        "systemname": sysname,
        "displayName": sysname,
        "displayname": sysname,
        "description": "Created via onboarding tool"
    }
    print("DEBUG: Trying JSON payload ->", payload_json)
    resp = api_call_json("/ECM/api/v5/createSecuritySystem", payload_json, "Security System")
    if resp is None:
        print("DEBUG: No resp from JSON attempt")
    else:
        print("DEBUG: JSON attempt status:", resp.status_code)
        print("DEBUG: JSON attempt body:", resp.text)
    try:
        body_json = resp.json() if resp is not None else {}
    except Exception:
        body_json = {}
    need_form_retry = False
    if resp is None:
        need_form_retry = True
    else:
        msg = ""
        if isinstance(body_json, dict):
            msg = (body_json.get("msg") or body_json.get("message") or "").lower()
        if resp.status_code not in (200, 201):
            if resp.status_code == 403:
                show_response("Security System", resp)
                return
            need_form_retry = True
        elif "systemname not passed" in msg or "systemname is required" in msg or "systemname not passed" in (resp.text or "").lower():
            need_form_retry = True
    if need_form_retry:
        payload_form = {
            "systemname": sysname,
            "displayname": sysname,
            "description": "Created via onboarding tool"
        }
        print("DEBUG: Trying FORM payload ->", payload_form)
        resp2 = api_call_form("/ECM/api/v5/createSecuritySystem", payload_form, "Security System (form)")
        if resp2 is None:
            print("DEBUG: No resp from FORM attempt")
            messagebox.showerror("Security System", "No response on form attempt.")
            return
        print("DEBUG: FORM attempt status:", resp2.status_code)
        print("DEBUG: FORM attempt body:", resp2.text)
        show_response("Security System", resp2)
        return
    show_response("Security System", resp)

def create_connection():
    conn_name = rest_entries["connectionName"].get().strip()
    conn_type = rest_entries["connectionType"].get().strip()
    sysname = rest_entries["systemName"].get().strip()
    if not (conn_name and conn_type and sysname):
        messagebox.showerror("Input required", "Provide Connection Name, Connection Type and System Name.")
        return
    payload_json = {
        "connectionName": conn_name,
        "connectionname": conn_name,
        "connectionType": conn_type,
        "connectiontype": conn_type,
        "systemName": sysname,
        "systemname": sysname,
        "description": "Created via onboarding tool"
    }
    print("DEBUG: Creating connection (JSON) ->", payload_json)
    resp = api_call_json("/ECM/api/v5/createConnection", payload_json, "Connection")
    if resp is None:
        messagebox.showerror("Connection", "No response returned.")
        return
    print("DEBUG: Connection resp:", resp.status_code, resp.text)
    try:
        body_json = resp.json()
    except Exception:
        body_json = {}
    need_form = resp.status_code not in (200, 201)
    if need_form:
        payload_form = {
            "connectionname": conn_name,
            "connectiontype": conn_type,
            "systemname": sysname,
            "description": "Created via onboarding tool"
        }
        print("DEBUG: Trying connection (FORM) ->", payload_form)
        resp2 = api_call_form("/ECM/api/v5/createConnection", payload_form, "Connection (form)")
        print("DEBUG: Connection form resp:", resp2.status_code if resp2 else "None", resp2.text if resp2 else "")
        show_response("Connection", resp2 if resp2 else resp)
        return
    show_response("Connection", resp)

# ----- Simplified create_endpoint using the Postman-proven payload shape -----
def create_endpoint():
    endpoint = rest_entries["endpointName"].get().strip()
    sysname = rest_entries["systemName"].get().strip()
    if not (endpoint and sysname):
        messagebox.showerror("Input required", "Provide Endpoint Name and System Name.")
        return

    # canonical minimal payload as per Postman & docs
    payload = {
        "endpointname": endpoint,
        "displayName": endpoint,
        "securitysystem": sysname,
        "description": "Created via onboarding tool"
    }

    # OPTIONAL: if you want to include the Postman extras, uncomment and customize
    # payload.update({
    #     "ownerType": "User",
    #     "owner": "admin",
    #     "accessquery": "access qry",
    #     "enableCopyAccess": "true",
    #     "createEntTaskforRemoveAcc": "true",
    #     "disableNewAccountRequestIfAccountExists": "true",
    #     "disableRemoveAccount": "true",
    #     "disableModifyAccount": "true",
    #     "blockInflightRequest": "true",
    #     "accountNameRule": "users.username",
    #     "userAccountCorrelationRule": "(users.customproperty7) = accounts.name",
    #     "connectionconfig": "{\"conf\":[{\"ADDUSERTOENT\":\"TRUE\"},{\"ADDMEMBERTOENT\":\"TRUE\"}]}",
    #     "requestable": True,
    #     "changePasswordAccessQuery": "changepwdaccessqry",
    #     "accountNameValidatorRegex": "accountNameValidatorRegextest",
    #     "statusConfig": "Enable,Lock"
    # })

    print("DEBUG: Endpoint payload ->", json.dumps(payload))
    resp = api_call_json("/ECM/api/v5/createEndpoint", payload, "Endpoint")
    if resp is None:
        messagebox.showerror("Endpoint", "No response returned.")
        return
    print("DEBUG: Endpoint resp:", resp.status_code, resp.text)
    # if server explicitly complains about missing 'securitysystem', show attempts to help debug
    if resp.status_code not in (200,201):
        try:
            body = resp.json()
            print("DEBUG: createEndpoint response JSON keys:", list(body.keys()))
        except Exception:
            pass
    show_response("Endpoint", resp)

def create_jobtrigger():
    job = rest_entries["jobName"].get().strip()
    jtype = rest_entries["jobType"].get().strip()
    endpoint = rest_entries["endpointName"].get().strip()
    if not (job and jtype and endpoint):
        messagebox.showerror("Input required", "Provide Job Name, Job Type and Endpoint Name.")
        return
    payload_json = {
        "jobName": job,
        "jobname": job,
        "jobType": jtype,
        "jobtype": jtype,
        "endpointName": endpoint,
        "endpointname": endpoint,
        "description": "Created via onboarding tool"
    }
    print("DEBUG: JobTrigger JSON ->", payload_json)
    resp = api_call_json("/ECM/api/v5/createJobTrigger", payload_json, "Job Trigger")
    if resp is None:
        messagebox.showerror("Job Trigger", "No response returned.")
        return
    print("DEBUG: JobTrigger resp:", resp.status_code, resp.text)
    if resp.status_code not in (200, 201):
        payload_form = {
            "jobname": job,
            "jobtype": jtype,
            "endpointname": endpoint,
            "description": "Created via onboarding tool"
        }
        print("DEBUG: JobTrigger FORM ->", payload_form)
        resp2 = api_call_form("/ECM/api/v5/createJobTrigger", payload_form, "Job Trigger (form)")
        show_response("Job Trigger", resp2 if resp2 else resp)
        return
    show_response("Job Trigger", resp)

# ----- Login handler -----
def login_action():
    global base_url, username, password, token
    base_url = env_url_entry.get().strip().rstrip("/")  # remove trailing slash
    username = user_entry.get().strip()
    password = pwd_entry.get().strip()
    if not (base_url and username and password):
        messagebox.showerror("Input required", "Provide Env URL, Username and Password.")
        return
    token = get_auth_token()
    if token:
        messagebox.showinfo("Login Success", "Authenticated successfully!")
    else:
        messagebox.showerror("Login Failed", "Invalid credentials or URL.")

# ----- UI -----
root = tk.Tk()
root.title("Saviynt Onboarding Tool (JSON + REST) - Create Endpoint (simple)")
root.geometry("950x750")
root.configure(bg="#f4f6f9")

canvas = tk.Canvas(root, bg="#f4f6f9")
scrollbar = tk.Scrollbar(root, orient="vertical", command=canvas.yview)
scrollable_frame = tk.Frame(canvas, bg="#f4f6f9")

scrollable_frame.bind(
    "<Configure>",
    lambda e: canvas.configure(scrollregion=canvas.bbox("all"))
)

canvas.create_window((0, 0), window=scrollable_frame, anchor="nw")
canvas.configure(yscrollcommand=scrollbar.set)
canvas.pack(side="left", fill="both", expand=True)
scrollbar.pack(side="right", fill="y")

header = tk.Label(scrollable_frame, text="⚡ Saviynt Onboarding Tool (JSON + REST) ⚡",
                  font=("Segoe UI", 16, "bold"), bg="#2e86de", fg="white", pady=12)
header.pack(fill="x")

# Login section
env_frame = tk.LabelFrame(scrollable_frame, text="Environment Login", bg="white", padx=10, pady=10)
env_frame.pack(padx=20, pady=10, fill="x")

tk.Label(env_frame, text="Saviynt Env URL").grid(row=0, column=0, sticky="w", padx=5, pady=5)
tk.Label(env_frame, text="Username").grid(row=1, column=0, sticky="w", padx=5, pady=5)
tk.Label(env_frame, text="Password").grid(row=2, column=0, sticky="w", padx=5, pady=5)

env_url_entry = tk.Entry(env_frame, width=50)
user_entry = tk.Entry(env_frame, width=50)
pwd_entry = tk.Entry(env_frame, width=50, show="*")

env_url_entry.grid(row=0, column=1, pady=5)
user_entry.grid(row=1, column=1, pady=5)
pwd_entry.grid(row=2, column=1, pady=5)

tk.Button(env_frame, text="Login", command=login_action).grid(row=3, column=1, pady=10, sticky="e")

# Load connectors_config.json
try:
    with open(CONFIG_FILE, "r", encoding='utf-8') as f:
        config = json.load(f)
except Exception as e:
    messagebox.showerror("Config Load Error", f"Could not load connectors_config.json:\n{e}")
    root.destroy()
    raise SystemExit

available_apps = {
    app: details for app, details in config.items()
    if os.path.exists(os.path.join(TEMPLATE_DIR, details["template_file"]))
}
if not available_apps:
    messagebox.showerror("Error", "No connector templates found!")
    root.destroy()
    raise SystemExit

# Dropdown area
top_frame = tk.Frame(scrollable_frame, bg="#f4f6f9")
top_frame.pack(padx=20, pady=12, fill="x")
ttk.Label(top_frame, text="Choose application to onboard:", font=("Segoe UI", 12, "bold")).pack(anchor="w")
combo_values = [PLACEHOLDER_SELECTION] + list(available_apps.keys())
combo_var = tk.StringVar(value=PLACEHOLDER_SELECTION)
combobox = ttk.Combobox(top_frame, textvariable=combo_var, values=combo_values, state="readonly", font=("Segoe UI", 11))
combobox.pack(fill="x", pady=6)

# Form card
form_card = tk.Frame(scrollable_frame, bg="white", bd=1, relief="solid")
form_card.pack(padx=20, pady=10, fill="both", expand=True)
form_frame = tk.Frame(form_card, bg="white")
form_frame.pack(padx=16, pady=16, fill="both", expand=True)

entries = {}
generate_btn = ttk.Button(scrollable_frame, text="Generate JSON", state="disabled")
generate_btn.pack(pady=14)

def generate(app, fields, template_file, entries):
    content = load_template(template_file)
    for fld in fields:
        key = f"<{fld['name']}>"
        val = entries[fld['name']].get()
        if val == fld.get("placeholder", f"Enter {fld['label']}"):
            val = ""
        content = content.replace(key, val)
    # replace refresh token placeholder if any
    for fld in fields:
        if "refreshtoken" in fld['name'].lower():
            rt_val = entries[fld['name']].get()
            if rt_val:
                content = content.replace("XXXX", rt_val)
    save_output(app, content)

def on_app_change(event):
    for w in form_frame.winfo_children():
        w.destroy()
    entries.clear()
    selection = combo_var.get()
    if selection == PLACEHOLDER_SELECTION or selection not in available_apps:
        generate_btn.config(state="disabled")
        return
    app = selection
    fields = available_apps[app]["fields"]
    for i, fld in enumerate(fields):
        lbl = ttk.Label(form_frame, text=fld['label'], background="white", font=("Segoe UI", 10))
        lbl.grid(row=i, column=0, sticky="w", padx=(2,8), pady=6)
        ent = tk.Entry(form_frame, font=("Segoe UI", 10), relief="solid", bd=1)
        ent.grid(row=i, column=1, sticky="ew", padx=(0,8), ipadx=4, ipady=4)
        form_frame.grid_columnconfigure(1, weight=1)
        placeholder = fld.get("placeholder", f"Enter {fld['label']}")
        is_password = (fld.get('type') == "password")
        add_placeholder(ent, placeholder, is_password)
        entries[fld['name']] = ent
    generate_btn.config(state="normal", command=lambda: generate(app, fields, available_apps[app]["template_file"], entries))

combobox.bind("<<ComboboxSelected>>", on_app_change)

# REST Object Details
rest_frame = tk.LabelFrame(scrollable_frame, text="REST Object Details", bg="white", padx=10, pady=10)
rest_frame.pack(padx=20, pady=10, fill="both", expand=True)

rest_entries = {}
rest_fields = [
    ("systemName", "Security System Name"),
    ("connectionName", "Connection Name"),
    ("connectionType", "Connection Type"),
    ("endpointName", "Endpoint Name"),
    ("jobName", "Job Name"),
    ("jobType", "Job Type")
]
for idx, (key, label) in enumerate(rest_fields):
    tk.Label(rest_frame, text=label).grid(row=idx, column=0, sticky="w", padx=5, pady=5)
    ent = tk.Entry(rest_frame, width=50)
    ent.grid(row=idx, column=1, padx=5, pady=5)
    rest_entries[key] = ent

# REST Action buttons
btn_frame = tk.LabelFrame(scrollable_frame, text="REST API Actions", bg="white", padx=10, pady=10)
btn_frame.pack(padx=20, pady=10, fill="x")
tk.Button(btn_frame, text="List Security Systems", command=list_security_systems).pack(side="left", padx=6, pady=5)
tk.Button(btn_frame, text="Create Security System", command=create_security_system).pack(side="left", padx=6, pady=5)
tk.Button(btn_frame, text="Create Connection", command=create_connection).pack(side="left", padx=6, pady=5)
tk.Button(btn_frame, text="Create Endpoint", command=create_endpoint).pack(side="left", padx=6, pady=5)
tk.Button(btn_frame, text="Create Job Trigger", command=create_jobtrigger).pack(side="left", padx=6, pady=5)

root.mainloop()
