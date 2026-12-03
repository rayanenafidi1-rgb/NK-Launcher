import tkinter as tk
from tkinter import filedialog, messagebox, ttk
import subprocess, threading, queue, os, re, json, shutil, urllib.request

BASE = os.path.dirname(os.path.abspath(__file__))
ENGINE = os.path.join(BASE, "nfd-engine.js")
GAME = os.path.expanduser("~/.local/share/nfd-launcher")
MODS = os.path.join(GAME, "mods")
CONFIG_DIR = os.path.expanduser("~/.config/nk-launcher")
CONFIG = os.path.join(CONFIG_DIR, "settings.json")
os.makedirs(CONFIG_DIR, exist_ok=True)
os.makedirs(MODS, exist_ok=True)

try:
    with open(CONFIG) as f:
        settings = json.load(f)
except:
    settings = {}

BG="#111713"; PANEL="#1b2720"; CARD="#26372b"
PURPLE="#49a64b"; WHITE="#f1f5ed"; MUTED="#a1b2a0"
GREEN="#78d66b"

app=tk.Tk()
app.title("NK Launcher 3.5.0")
app.geometry("1100x730")
app.minsize(900,650)
app.configure(bg=BG)

app_logo = None
try:
    from PIL import Image, ImageTk
    _im = Image.open(os.path.join(BASE, "icon.png")).convert("RGBA")
    _im.thumbnail((20, 20))
    app_logo = ImageTk.PhotoImage(_im)
except ImportError:
    try:
        _img = tk.PhotoImage(file=os.path.join(BASE, "icon.png"))
        factor = max(1, (max(_img.width(), _img.height()) + 39) // 40)
        app_logo = _img.subsample(factor, factor)
    except Exception:
        pass
except Exception as e:
    print("Logo loading error:", e)

if app_logo:
    app.iconphoto(True, app_logo)

messages=queue.Queue()
proc=None
skin_image=None
background_image=None
pages={}

def save():
    settings["username"]=username.get()
    settings["ram"]=ram.get()
    with open(CONFIG,"w") as f:
        json.dump(settings,f,indent=2)

def label(parent,text,size=10,color=WHITE,bold=False,bg=None,**kw):
    return tk.Label(parent,text=text,bg=bg or parent["bg"],fg=color,
        font=("DejaVu Sans",size,"bold" if bold else "normal"),**kw)

def button(parent,text,command,color=CARD,fg=WHITE):
    return tk.Button(parent,text=text,command=command,bg=color,fg=fg,
        activebackground=PURPLE,activeforeground="white",
        relief="flat",bd=0,cursor="hand2",
        font=("DejaVu Sans",10,"bold"),padx=13,pady=11)

def show_page(name):
    for page in pages.values():
        page.pack_forget()
    pages[name].pack(fill="both",expand=True)
    for key,b in nav_buttons.items():
        b.configure(bg=PURPLE if key==name else PANEL,
                    fg=WHITE if key==name else MUTED)

def native_file_picker(title, file_filter):
    try:
        result = subprocess.run(
            ["zenity", "--file-selection", f"--title={title}",
             f"--file-filter={file_filter}"],
            capture_output=True, text=True
        )
        return result.stdout.strip() if result.returncode == 0 else ""
    except FileNotFoundError:
        return filedialog.askopenfilename(title=title)

def save_image(path,kind):
    global skin_image,background_image
    try:
        from PIL import Image, ImageTk
        im=Image.open(path).convert("RGBA")
        im.thumbnail((180,220) if kind=="skin" else (850,180))
        photo=ImageTk.PhotoImage(im)
    except ImportError:
        try:
            photo=tk.PhotoImage(file=path)
        except:
            messagebox.showerror("NK Launcher","Install Pillow to preview JPG images. PNG is supported.")
            return
    except Exception as e:
        messagebox.showerror("NK Launcher",str(e))
        return
    if kind=="skin":
        skin_image=photo
        skin_preview.configure(image=photo,text="")
    else:
        background_image=photo
        hero.configure(image=photo,text="")

def choose_skin():
    path=filedialog.askopenfilename(filetypes=[("Minecraft skin PNG","*.png")])
    if not path:
        return
    name=username.get().strip()
    if not re.fullmatch(r"[A-Za-z0-9_]{3,16}",name):
        messagebox.showerror("NK Launcher","Enter a valid username first.")
        return
    skin_dir=os.path.join(GAME,"CustomSkinLoader","LocalSkin","skins")
    os.makedirs(skin_dir,exist_ok=True)
    target=os.path.join(skin_dir,name+".png")
    if os.path.abspath(path)!=os.path.abspath(target):
        shutil.copy2(path,target)
    settings["skin"]=target
    save()
    save_image(target,"skin")
    messagebox.showinfo("NK Launcher","Skin installed! Start Minecraft with Fabric to use it.")

def choose_background():
    path=filedialog.askopenfilename(filetypes=[("Images","*.png *.jpg *.jpeg *.gif")])
    if path:
        settings["background"]=path
        save()
        save_image(path,"background")

def refresh_mods():
    mods_list.delete(0,"end")
    files=sorted(f for f in os.listdir(MODS) if f.lower().endswith(".jar"))
    for f in files:
        mods_list.insert("end","  "+f)
    mods_count.configure(text=f"{len(files)} MOD FILE(S)")

def upload_mods():
    files=filedialog.askopenfilenames(
        title="Select Minecraft mod JAR files",
        filetypes=[("Minecraft mods","*.jar")])
    added=0
    for path in files:
        if not path.lower().endswith(".jar"):
            continue
        target=os.path.join(MODS,os.path.basename(path))
        if os.path.exists(target):
            messagebox.showwarning("NK Launcher",os.path.basename(path)+" already exists.")
            continue
        shutil.copy2(path,target)
        added+=1
    refresh_mods()
    if added:
        messagebox.showinfo("NK Launcher",f"Added {added} mod file(s) to your mods folder.")

def install_essentials():
    projects=["sodium","customskinloader","fabric-api"]
    installed=[]
    try:
        for slug in projects:
            url=("https://api.modrinth.com/v2/project/"+slug+
                 "/version?game_versions=%5B%221.21.1%22%5D&loaders=%5B%22fabric%22%5D")
            req=urllib.request.Request(url,headers={"User-Agent":"NKLauncher/3.5.0"})
            with urllib.request.urlopen(req,timeout=30) as response:
                versions=json.loads(response.read().decode())
            if not versions:
                raise Exception("No compatible 1.21.1 Fabric version found for "+slug)
            version=next((v for v in versions if v.get("version_type")=="release"),versions[0])
            files=version.get("files",[])
            if not files:
                raise Exception("No download file found for "+slug)
            file=next((f for f in files if f.get("primary")),files[0])
            target=os.path.join(MODS,file["filename"])
            if not os.path.isfile(target):
                req=urllib.request.Request(file["url"],headers={"User-Agent":"NKLauncher/3.5.0"})
                with urllib.request.urlopen(req,timeout=60) as response:
                    with open(target,"wb") as output:
                        output.write(response.read())
            installed.append(slug)
        refresh_mods()
        messagebox.showinfo("NK Launcher","Installed: "+", ".join(installed))
    except Exception as e:
        messagebox.showerror("Mod installation failed",str(e))

def remove_mod():
    selected=mods_list.curselection()
    if not selected:
        messagebox.showinfo("NK Launcher","Select a mod first.")
        return
    filename=mods_list.get(selected[0]).strip()
    if messagebox.askyesno("Remove mod","Remove "+filename+"?"):
        os.remove(os.path.join(MODS,filename))
        refresh_mods()

def open_mods():
    os.makedirs(MODS,exist_ok=True)
    subprocess.Popen(["xdg-open",MODS])

def open_game():
    os.makedirs(GAME,exist_ok=True)
    subprocess.Popen(["xdg-open",GAME])

def log(msg):
    console.configure(state="normal")
    console.insert("end",str(msg).rstrip()+"\n")
    console.see("end")
    console.configure(state="disabled")

def read_output(p):
    for line in p.stdout:
        messages.put(line)
    p.wait()
    messages.put("[PROCESS FINISHED]")

def play():
    global proc
    name=username.get().strip()
    if name.lower() == "ms_yazidi":
        video = os.path.join(BASE, "nokia.mp4")
        if not os.path.isfile(video):
            messagebox.showerror("NK Launcher", "nokia.mp4 was not found!")
            return
        try:
            import cv2
            app.withdraw()
            cap = cv2.VideoCapture(video)
            if not cap.isOpened():
                raise RuntimeError("Cannot open nokia.mp4")
            cv2.namedWindow("NK Launcher", cv2.WINDOW_NORMAL)
            cv2.setWindowProperty("NK Launcher", cv2.WND_PROP_FULLSCREEN, cv2.WINDOW_FULLSCREEN)
            while True:
                ok, frame = cap.read()
                if not ok:
                    break
                cv2.imshow("NK Launcher", frame)
                if cv2.waitKey(25) & 0xFF == 27:
                    break
            cap.release()
            cv2.destroyAllWindows()
            app.destroy()
        except Exception as e:
            cv2.destroyAllWindows()
            messagebox.showerror("Video error", str(e))
            app.deiconify()
        return
    if not re.fullmatch(r"[A-Za-z0-9_]{3,16}",name):
        messagebox.showerror("NK Launcher","Username must contain 3–16 letters, numbers or underscores.")
        return
    if proc and proc.poll() is None:
        messagebox.showinfo("NK Launcher","Minecraft is already running.")
        return
    if not os.path.isfile(ENGINE):
        messagebox.showerror("NK Launcher","Minecraft engine is missing.")
        return
    save()
    status.configure(text="● STARTING MINECRAFT",fg="#e8c36a")
    log("Starting Minecraft 1.21.1 as "+name)
    try:
        proc=subprocess.Popen(["node",ENGINE,name,ram.get()],cwd=BASE,
            stdout=subprocess.PIPE,stderr=subprocess.STDOUT,
            text=True,bufsize=1)
        threading.Thread(target=read_output,args=(proc,),daemon=True).start()
    except Exception as e:
        status.configure(text="● ERROR",fg="#ff7777")
        log(str(e))

def stop():
    if proc and proc.poll() is None:
        proc.terminate()
        log("Stop requested.")
    else:
        log("No running game.")

# HEADER
header=tk.Frame(app,bg="#18251c",height=72)
header.pack(fill="x")
header.pack_propagate(False)
if app_logo:
    tk.Label(header, image=app_logo, bg="#18251c").pack(side="left", padx=(20, 6))
label(header,"NK",28,PURPLE,True).pack(side="left",padx=(0,7))
label(header,"LAUNCHER",17,WHITE,True).pack(side="left")
label(header,"VERSION 3.5.0  •  MINECRAFT JAVA",9,MUTED,True).pack(side="right",padx=25)

# BODY
body=tk.Frame(app,bg=BG)
body.pack(fill="both",expand=True)

sidebar=tk.Frame(body,bg="#18251c",width=190)
sidebar.pack(side="left",fill="y")
sidebar.pack_propagate(False)
label(sidebar,"MENU",9,MUTED,True).pack(anchor="w",padx=20,pady=(25,12))

nav_buttons={}
for name,title in [("home","⌂   HOME"),("skin","♟   SKIN"),("mods","▦   MODS")]:
    b=button(sidebar,title,lambda n=name:show_page(n),PANEL,MUTED)
    b.pack(fill="x",padx=12,pady=5)
    nav_buttons[name]=b

label(sidebar,"NK LAUNCHER",9,"#718a72",True).pack(side="bottom",pady=18)

main=tk.Frame(body,bg=BG)
main.pack(side="left",fill="both",expand=True,padx=24,pady=20)

# HOME PAGE
home=tk.Frame(main,bg=BG)
pages["home"]=home
label(home,"WELCOME TO YOUR WORLD",23,WHITE,True).pack(anchor="w")
label(home,"Build your world. Choose your style. Start playing.",10,MUTED).pack(anchor="w",pady=(4,15))
owner_greeting = label(home, "", 12, "#ffd45c", True)
owner_greeting.pack(anchor="w", pady=(5, 8))

def update_owner_greeting(event=None):
    name = username.get().strip().lower()
    if name in ("imraneexe", "nfd_rayane"):
        owner_greeting.configure(text="👑 HELLO OWNER! WELCOME TO NK LAUNCHER")
    else:
        owner_greeting.configure(text="")


hero=tk.Label(home,text="NK LAUNCHER  •  YOUR MINECRAFT WORLD",
    bg="#263f2a",fg="#d8f5cf",font=("DejaVu Sans",22,"bold"),height=5)
hero.pack(fill="x",pady=(0,16))
button(home,"CHANGE MINECRAFT BACKGROUND",choose_background,PANEL).pack(anchor="e",pady=(0,12))

profile=tk.Frame(home,bg=PANEL,padx=20,pady=17)
profile.pack(fill="x")
label(profile,"PLAYER PROFILE",11,PURPLE,True).pack(anchor="w")
label(profile,"Username",9,MUTED).pack(anchor="w",pady=(12,5))
username=tk.Entry(profile,bg=CARD,fg=WHITE,insertbackground=WHITE,
    relief="flat",font=("DejaVu Sans",13))
username.insert(0,settings.get("username","Player"))
username.pack(fill="x",ipady=10)
username.bind("<KeyRelease>", update_owner_greeting)
username.bind("<FocusOut>", update_owner_greeting)
update_owner_greeting()

row=tk.Frame(profile,bg=PANEL)
row.pack(fill="x",pady=(15,0))
leftcol=tk.Frame(row,bg=PANEL)
leftcol.pack(side="left",fill="x",expand=True,padx=(0,10))
rightcol=tk.Frame(row,bg=PANEL)
rightcol.pack(side="left",fill="x",expand=True)

label(leftcol,"VERSION",9,PURPLE,True).pack(anchor="w")
label(leftcol,"Minecraft 1.21.1",11,WHITE,True,bg=CARD,padx=12,pady=12).pack(fill="x",pady=6)
label(rightcol,"JAVA MEMORY",9,PURPLE,True).pack(anchor="w")
ram=tk.StringVar(value=settings.get("ram","1G"))
ram_box=ttk.Combobox(rightcol,textvariable=ram,values=["1G","1536M","2G"],state="readonly")
ram_box.pack(fill="x",pady=6,ipady=6)

status=label(home,"● NK LAUNCHER READY",9,GREEN,True)
status.pack(anchor="w",pady=12)
button(home,"▶   RUN MINECRAFT",play,PURPLE).pack(fill="x")
button(home,"⚡   GOLD RUN",play,"#d6a52e","#17120a").pack(fill="x",pady=(8,0))
button(home,"■   STOP GAME",stop,CARD).pack(fill="x",pady=7)
button(home,"OPEN GAME FOLDER",open_game,CARD).pack(fill="x")

# SKIN PAGE
skin=tk.Frame(main,bg=BG)
pages["skin"]=skin
label(skin,"PLAYER SKIN",23,WHITE,True).pack(anchor="w")
label(skin,"Choose a PNG skin to install for your offline username.",10,MUTED).pack(anchor="w",pady=(4,20))
skin_card=tk.Frame(skin,bg=PANEL,padx=25,pady=25)
skin_card.pack(fill="both",expand=True)
skin_preview=tk.Label(skin_card,text="NO SKIN SELECTED",bg=CARD,fg=MUTED,
    width=25,height=12,font=("DejaVu Sans",11,"bold"))
skin_preview.pack(pady=15)
button(skin_card,"UPLOAD SKIN IMAGE",choose_skin,PURPLE).pack(pady=10)
label(skin_card,"Installed locally through CustomSkinLoader. Other players may need the same skin mod.",
    9,MUTED).pack(pady=10)

# MODS PAGE
mods=tk.Frame(main,bg=BG)
pages["mods"]=mods
label(mods,"MOD MANAGER",23,WHITE,True).pack(anchor="w")
label(mods,"Add and manage your Minecraft JAR mod files.",10,MUTED).pack(anchor="w",pady=(4,18))

mod_card=tk.Frame(mods,bg=PANEL,padx=20,pady=18)
mod_card.pack(fill="both",expand=True)
label(mod_card,"INSTALLED MOD FILES",12,WHITE,True).pack(anchor="w")
mods_count=label(mod_card,"0 MOD FILE(S)",9,PURPLE,True)
mods_count.pack(anchor="w",pady=8)

mods_list=tk.Listbox(mod_card,bg=CARD,fg=WHITE,
    selectbackground=PURPLE,selectforeground="white",
    font=("DejaVu Sans",10),relief="flat",bd=0,
    highlightthickness=0,height=12)
mods_list.pack(fill="both",expand=True,pady=8)

button(mod_card,"⚡  INSTALL SODIUM + SKIN SUPPORT",install_essentials,PURPLE).pack(fill="x",pady=5)
button(mod_card,"＋  UPLOAD JAR MODS",upload_mods,PURPLE).pack(fill="x",pady=5)
button(mod_card,"REMOVE SELECTED MOD",remove_mod,CARD).pack(fill="x",pady=5)
button(mod_card,"OPEN MODS FOLDER",open_mods,CARD).pack(fill="x",pady=5)

label(mods,"NOTE: Mods need a compatible Fabric or Forge installation to load.",
      9,MUTED).pack(anchor="w",pady=10)

# CONSOLE
console_box=tk.Frame(app,bg="#0b100c")
console_box.pack(fill="x",side="bottom")
label(console_box,"NK CONSOLE",8,MUTED,True,bg="#0b100c").pack(anchor="w",padx=12,pady=(7,2))
console=tk.Text(console_box,height=3,bg="#0b100c",fg="#b9c2d8",
    font=("DejaVu Sans Mono",8),relief="flat",wrap="word",
    padx=12,pady=5)
console.pack(fill="x")
console.insert("end","NK Launcher ready.\n")
console.configure(state="disabled")

def poll():
    while not messages.empty():
        msg=messages.get()
        log(msg)
        if "[PROCESS FINISHED]" in msg:
            status.configure(text="● GAME CLOSED",fg=MUTED)
    app.after(150,poll)

if settings.get("skin") and os.path.isfile(settings["skin"]):
    save_image(settings["skin"],"skin")
if settings.get("background") and os.path.isfile(settings["background"]):
    save_image(settings["background"],"background")

refresh_mods()
show_page("home")
app.after(150,poll)
app.mainloop()
