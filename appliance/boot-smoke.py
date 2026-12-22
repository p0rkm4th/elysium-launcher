"""Disposable VM: require a real Xfce live desktop screenshot, not a boot menu."""
import argparse, pathlib, subprocess, socket, time, tempfile, os, re
p=argparse.ArgumentParser();p.add_argument("iso",type=pathlib.Path);p.add_argument("out",type=pathlib.Path)
p.add_argument("--uefi",action="store_true");a=p.parse_args()
a.out.mkdir(parents=True,exist_ok=True)
with tempfile.TemporaryDirectory(prefix="elysium-vm-") as d:
    s=pathlib.Path(d)/"monitor"
    cmd=["qemu-system-x86_64","-m","3072","-smp","2","-boot","d","-cdrom",str(a.iso.resolve()),"-display","none","-monitor","unix:"+str(s)+",server=on,wait=off","-nic","none","-no-reboot"]
    if os.access("/dev/kvm",os.R_OK|os.W_OK):cmd.extend(["-accel","kvm"])
    else:cmd.extend(["-accel","tcg"])
    if a.uefi:
        firmware=next((x for x in ["/usr/share/OVMF/OVMF_CODE_4M.fd","/usr/share/OVMF/OVMF_CODE.fd"] if pathlib.Path(x).is_file()),None)
        if not firmware:raise RuntimeError("UEFI firmware missing")
        cmd += ["-bios",firmware]
    typ="uefi" if a.uefi else "bios"
    with (a.out/(typ+".log")).open("wb") as logs:
      proc=subprocess.Popen(cmd,stdout=logs,stderr=logs)
      try:
        for _ in range(40):
            if s.exists():break
            if proc.poll() is not None:raise RuntimeError("VM exited")
            time.sleep(.5)
        def monitor(value):
            with socket.socket(socket.AF_UNIX) as sock:
                sock.settimeout(8);sock.connect(str(s));sock.recv(4096);sock.sendall((value+"\n").encode());time.sleep(.2)
                return sock.recv(8192)
        time.sleep(10)
        # The stock GRUB/ISOLINUX menu defaults to the live session.
        monitor("sendkey ret")
        result=a.out/(typ+".ppm")
        for _ in range(40):
            if proc.poll() is not None:raise RuntimeError("VM exited")
            time.sleep(15)
            monitor("screendump "+str(result.resolve()))
            if not result.is_file():continue
            ocr=subprocess.run(["tesseract",str(result),"stdout"],capture_output=True,text=True,timeout=15).stdout
            print(typ,ocr[:500].replace("\n"," "),flush=True)
            (a.out/(typ+".txt")).write_text(ocr)
            if re.search(r"install\s+linux\s+mint",ocr,re.I) and not re.search(r"start linux mint|compatibility mode|boot menu",ocr,re.I):
                print(typ,"live desktop reached",flush=True);break
        else:raise RuntimeError(typ+" live desktop was not verified within 10 minutes")
      finally:
        proc.terminate()
        try:proc.wait(timeout=10)
        except subprocess.TimeoutExpired:proc.kill();proc.wait()
