#!/usr/bin/env python3
"""What bproc does with disks, fstab and the mount table where there is no original, beside the original.

usage: disks.py BPROC [SEED SECONDS]      as root in a throwaway privileged container with loop devices

The original is moved out of its place first, so bproc finds none. After every command the status, the output and
the mount table have to be the same, or bproc refuses with 127 and has changed nothing. Texts of errors may differ,
but not whether there is one. In the rows of DANGER it has to refuse.
"""
import json, os, random, re, shlex, shutil, subprocess, sys, time

MAKE = {"ext2": "mkfs.ext2 -q -F -L two", "ext3": "mkfs.ext3 -q -F -L three", "ext4": "mkfs.ext4 -q -F -L exlabel -U 11111111-2222-3333-4444-555555555555", "ext4bare": "mkfs.ext4 -q -F -O ^has_journal,^extent,^64bit,^metadata_csum,^flex_bg,^huge_file,^dir_nlink,^extra_isize",
        "fat12": "mkfs.vfat -F 12 -n TWELVE", "fat16": "mkfs.vfat -F 16 -n SIXTEEN -i ABCD1234", "fat32": "mkfs.vfat -F 32 -n 'FAT LABEL' -i 1234ABCD", "fatnone": "mkfs.vfat -F 32", "exfat": "mkfs.exfat -q -L Exlab", "xfs": "mkfs.xfs -q -f -L xlab", "btrfs": "mkfs.btrfs -q -f -L blab",
        "swap": "mkswap -q", "empty": "true", "luks": "printf 'LUKS\\272\\276' | dd conv=notrunc status=none of=", "twin1": "mkfs.ext4 -q -F -L TWIN -U 77777777-2222-3333-4444-555555555555", "twin2": "mkfs.ext4 -q -F -L TWIN -U 77777777-2222-3333-4444-555555555555", "raid090": "RAID", "raid10": "RAID", "raid11": "RAID", "raid12": "RAID", "raidfat": "RAID", "lvm": "RAID", "luks2": "RAID", "zfs": "RAID", "ddf": "RAID", "behind": "RAID", "short": "RAID", "udf": "RAID", "zeros": "printf x | dd conv=notrunc status=none bs=1 seek=510 of="}
TREES = {"squashfs": "mksquashfs /etc/default {} -quiet -no-progress >/dev/null", "iso": "genisoimage -quiet -V ISOLAB -o {} /etc/default"}
STD = """/dev/ext4 /m/a ext4 noatime,errors=remount-ro 0 1
tmp /m/b tmpfs size=1m,nosuid,x-foo=bar,noauto 0 0
LABEL=exlabel /m/e auto noauto,ro 0 2
UUID=1234-ABCD /m/c vfat ro 0 2
swapdev none swap sw 0 0
/m/a /m/d none bind 0 0"""
PLAIN = [k for k in [*MAKE, *TREES] if MAKE.get(k) != "RAID"]
ROWS = [(None, [f"mount /dev/{k} /m/a", "umount /m/a", f"mount -t auto /dev/{k} /m/a"]) for k in PLAIN]
ROWS += [(None, l) for l in [
    ["mount -o ro,noatime /dev/fat32 /m/a", "mount -r /dev/ext4 /m/b", "mount /dev/ext4 /m/c", "mount -o noexec /dev/fat16 /m/link"], ["mount /dev/ext4 /m/nodir", "mount /dev/nosuch /m/a", "mount /dev/zero /m/a", "mount /m/b /m/a", "mount -o bogus /dev/ext4 /m/a"],
    ["mount -t vfat,ext4 /dev/ext4 /m/a", "mount -t ext4,vfat /dev/fat32 /m/b"], ["mount UUID=11111111-2222-3333-4444-555555555555 /m/a", "mount LABEL=exlabel /m/b", "mount -L 'FAT LABEL' /m/c", "mount -U ABCD-1234 /m/d", "mount 'LABEL=\"SIXTEEN\"' /m/e"],
    ["mount LABEL=nosuch /m/a", "mount UUID=nosuch /m/a", "mount -L xlab /m/a", "mount LABEL=blab /m/b", "mount LABEL=Exlab /m/c", "mount LABEL=ISOLAB /m/d", "mount LABEL=two /m/e"], ["mount -L exlabel", "mount LABEL=TWELVE /m/a -o ro", "mount /m/a -L TWELVE"],
    ["mount -t tmpfs t /m/a", "mkdir /m/a/x", "mount -t tmpfs u /m/a/x", "mkdir /m/a/x/y", "mount -t tmpfs v /m/a/x/y", "mount -t tmpfs over /m/a/x", "umount -R /m/a/x/y", "umount -R /m/a", "umount -R /m/a", "umount -R /m/zz"],
    ["mount -t tmpfs t /m/a", "mkdir /m/a/x", "mount -t tmpfs u /m/a/x", "umount -R /m/link", "mount -t tmpfs t /m/b", "mount -t tmpfs t2 /m/b", "umount -R /m/c /m/b", "umount -R t /m/zz /m/d", "umount --recursive /m/b"], ["mount -t tmpfs t /m/a", "mount -t tmpfs t /m/ab 2>/dev/null", "umount -Rl /m/a"],
    ["mount -t tmpfs one /m/a", "mount -t tmpfs two /m/b", "mount -t tmpfs two /m/c", "mount /dev/ext4 /m/d", "umount one", "umount two", "umount two", "umount two", "umount /dev/ext4", "umount /dev/ext4", "umount /dev/fat32", "umount one /dev/ext4 /m/zz"],
    ["mount /dev/ext4 /m/a", "mount --bind /m/a /m/c", "umount /dev/ext4", "umount /dev/ext4"], ["mount -t tmpfs t /m/a", "mount -t proc p /m/b", "mount -t sysfs s /m/c", "umount -a"], ["mount /dev/fat32 /m/a", "umount --all"]]]
ROWS += [(STD, l) for l in [["mount /m/a", "mount /m/b", "mount -o size=2m,suid /m/b", "mount UUID=1234-ABCD", "mount /dev/ext4", "mount /m/link", "mount /m/zz", "mount nosuch", "mount /m/d", "mount -r /m/b"], ["mount none", "mount swapdev", "mount tmp", "mount /m/e", "cd /m", "mount b", "mount ./a"],
         ["mount -a", "mount -a", "umount /m/d", "mount -a", "umount /m/c /m/d /m/a", "mount -av", "mount -a -v", "mount --all"], ["mount -a -o nodev", "umount -a"], ["mount /m/a", "mount -av"], ["mount -t tmpfs other /m/a", "mount -av"]]]
ROWS += [("u /m/c tmpfs user 0 0\nv /m/d tmpfs owner,exec 0 0\nw /m/e tmpfs users,exec,x-a 0 0", ["mount u", "mount -o exec u", "mount v", "mount -a"]),
         ("/dev/nosuch /m/a ext4 defaults 0 0\n/dev/nosuch2 /m/b auto nofail 0 0\nt /m/nodir tmpfs defaults 0 0\nt2 /m/c tmpfs defaults 0 0\nLABEL=nosuch /m/d ext4 defaults 0 0\nLABEL=nosuch /m/d ext4 nofail 0 0\nx /m/d bogusfs defaults 0 0", ["mount -a", "mount -a", "mount -av"]),
         ("/dev/nosuch /m/a ext4 defaults 0 0\nt /m/nodir tmpfs defaults 0 0", ["mount -a", "mount /m/a"]), ("t\\040x /m/a tmpfs\nshort /m/b\nt3 /m/c tmpfs defaults\n\n   t4   /m/d\ttmpfs   rw   0   0  # c\n#", ["mount -a", "mount /m/b"]), ("t /m/with\\040blank tmpfs defaults 0 0", ["mount -a", "mount '/m/with blank'", "umount '/m/with blank'"]),
         ("t /m/a tmpfs size=1m 0 0\nt /m/a tmpfs size=2m 0 0\nw /m/b tmpfs defaults 0 0\n/ / ext4 defaults 0 0\nproc /proc proc defaults 0 0\nnone /sys sysfs defaults 0 0\nnone /m/c proc defaults 0 0", ["mount /m/a", "mount -a", "mount -av"]), ("/dev/ext4 /m/a auto defaults 0 0\n/dev/fat32 /m/b vfat,ext4 defaults 0 0\n/dev/empty /m/c auto defaults 0 0", ["mount -a"]),
         ("", ["mount -a", "mount /m/a"]), ("/dev/ext4 /m/link ext4 defaults 0 0", ["mount -a", "mount -a", "mount /m/a"]), ("t /m/a tmpfs nosuid 0 0\nt /m/b tmpfs nodev 0 0", ["mount t", "mount -a", "umount t", "mount -a"]), ("/m/f /m/g none bind,ro 0 0\n/m/nofile /m/g none bind 0 0\n/m/nofile /m/g none bind,nofail 0 0", ["mount -a", "mount -a"])]

ONE = "/dev/ext4 /m/a ext4 {} 0 0"
# Here bproc may only refuse: what is certain to the original isn't to it.
DANGER = [(None, [c]) for k in MAKE if MAKE[k] == "RAID" for c in (f"mount /dev/{k} /m/a", f"mount -t auto /dev/{k} /m/a", f"mount -o ro /dev/{k} /m/a", f"mount LABEL=L{k} /m/a", f"mount -L L{k} /m/a")]
DANGER += [(None, [c]) for c in ("mount LABEL=TWIN /m/a", "mount -L TWIN /m/a", "mount UUID=77777777-2222-3333-4444-555555555555 /m/a", "mount -o X-mount.subdir=sub /dev/ext4 /m/a", "mount -o x-mount.mkdir /dev/ext4 /m/new", "mount -t tmpfs -o X-mount.mode=700,X-mount.owner=1000 t /m/a", "mount -o loop /tmp/disk-ext4 /m/a", "mount /tmp/disk-ext4 /m/a", "umount LABEL=exlabel", "umount -a -t tmpfs", "umount -R /", "mount -a -t ext4")]
DANGER += [(f"/dev/{k} /m/a auto defaults 0 0\nt /m/b tmpfs defaults 0 0", ["mount -a"]) for k in MAKE if MAKE[k] == "RAID"] + [(f"LABEL={n} /m/a auto defaults 0 0\nt /m/b tmpfs defaults 0 0", ["mount -a"]) for n in ("TWIN", "Lraid10")] + [("t /m/b tmpfs defaults 0 0\n" + ONE.format("ro"), [c]) for c in ("mount -t tmpfs /m/a", "mount -t vfat /m/a", "mount -t ext4 /m/a")]
DANGER += [("t /m/b tmpfs defaults 0 0\n" + l, [c]) for c in ("mount -a", "mount /m/a", "mount /m/b") for l in ("/dev/ext4 /m/a ext4 defaults, ro 0 0", "/dev/ext4 /m/a ext4 #ro", "/dev/ext4 /m/a ext4 defaults x y", "/dev/ext4 /m/a ext4 ro 0 x", "/dev/ext4 /m/a ext4 ro 0x1 0", "/dev/ext4 /m/a ext4 ro 1.5 0", "/dev/ext4 /m/a ext4 ro 0 0#x", "/dev/ext4 /m/a ext4 ro #0 0", "/dev/ext4 /m/a", "/dev/ext4", "/dev/ext4 /m/a ext4 ro 0 0 0", "/dev/ext4 /m/a ext4 ro 0 0\r", "/dev/ext4 /m/a ext4 ro -1 0", "\"/dev/ext4\" /m/a ext4 ro 0 0")]
DANGER += [(ONE.format(o), [c]) for c in ("mount -a", "mount /m/a") for o in ("X-mount.subdir=sub", "x-systemd.automount", "comment=a", "X-mount.idmap=u:0:1:1", "ro,,noatime", "loop", "offset=4096", "uhelper=x", "helper=x", "verity.hashdevice=x", "rbind", "shared", "remount", "encryption=x", "ro=recursive")]
TREE = ["mount -t tmpfs t /m/a", "mkdir /m/a/x", "mount -t tmpfs u /m/a/x"]
DANGER += [(None, TREE + ["mount -t tmpfs v /m/a", "umount -R /m/a"]), (None, TREE + ["mount -t tmpfs v /m/a/x", "umount -R /m/a"]), (None, ["mount -t tmpfs v /m/b"] + TREE[:2] + ["mount --move /m/b /m/a/x", "umount -R /m/a"]), (None, TREE + ["mount --make-shared /m/a", "umount -R /m/a"]), (None, TREE + ["umount -R /m/a /m/a/x"]), (None, TREE + ["mount -t tmpfs v /m/a", "umount -a"])]
ROWS += [(None, ["mount -r /dev/ext4 /m/a", "mount -w /dev/ext4 /m/b", "mount -o rw /dev/ext4 /m/c"])]

FAKES = ["24 1 {} / / rw,relatime - ext4 /dev/root rw\n25 24 0:5 / /dev rw,nosuid - devtmpfs devtmpfs rw\n", "24 1 7:0 / / rw - ext4 /dev/loop0 rw\n26 1 0:5 / /x//deleted rw - tmpfs none rw\n27 1 0:6 /sub /y rw shared:1 - btrfs /dev/zz rw,subvol=/sub\n", "24 1 99:99 / / rw - ext4 /dev/root rw\n"]

DEBIAN = "/opt/debian"

def table(names):
    out = []
    for l in open("/proc/self/mountinfo"):
        w = l.split(); k = w.index("-")
        # The same disk may have several names.
        out.append(" ".join([w[3], w[4], w[5], w[k + 1], names.get(w[2], w[k + 2]), re.sub(r"(,?)(inode64|ssd|discard=async)", "", w[k + 3])]))
    return out

def inner(folder):
    fstab, steps, names = json.load(sys.stdin); done = []
    run = lambda *w: subprocess.run(w, check=True)
    run(DEBIAN + "/mount", "--make-rprivate", "/"); run(DEBIAN + "/mount", "-t", "tmpfs", "test", "/m"); run(DEBIAN + "/mount", "-t", "tmpfs", "run", "/run")
    for d in ("a", "b", "c", "d", "e", "ab", "with blank"): os.makedirs("/m/" + d)
    for f in "fg": open("/m/" + f, "w").write(f)
    os.symlink("/m/a", "/m/link"); open("/m/.fstab", "w").write((fstab or "") + "\n"); run(DEBIAN + "/mount", "--bind", "/m/.fstab", "/etc/fstab")
    for step in steps:
        words = shlex.split(step); quiet = "2>/dev/null" in words; words = [w for w in words if w != "2>/dev/null"]
        if words[0] == "cd": os.chdir(words[1]); continue
        if words[0] == "mkdir": os.makedirs(words[1], exist_ok=True); continue
        r = subprocess.run(words, executable=f"{folder}/{words[0]}", capture_output=True, text=True, stdin=subprocess.DEVNULL, env={"PATH": "/usr/bin"})
        # The original also prints what the kernel has to say about a disk.
        r.stdout = re.sub(r"mount warning:\n(?: +.*\n)*", "", r.stdout)
        try: t = table(names)
        except FileNotFoundError: t = ["no /proc"]
        done.append({"call": step, "status": r.returncode, "out": r.stdout, "err": bool(r.stderr), "table": t, "text": r.stderr})
    json.dump(done, sys.stdout)

def go(folder, fstab, steps, names):
    r = subprocess.run(["unshare", "-m", sys.executable, "-B", os.path.abspath(__file__), "--inner", folder], input=json.dumps([fstab, steps, names]), capture_output=True, text=True, timeout=90)
    if r.returncode: sys.exit("the test itself failed: " + r.stderr[-700:])
    return json.loads(r.stdout)

def member(name, path):
    """A disk that carries a whole file system and belongs to something larger, as its owner would have made it."""
    size, inner = 48 << 20, (48 << 20) - (1 << 20); magic = (0xa92b4efc).to_bytes(4, "little")
    if name in ("short", "ddf", "lvm", "luks2", "zfs", "udf"): inner = size
    subprocess.run(["rm", "-f", path]); subprocess.run(["truncate", "-s", str(inner), path], check=True)
    subprocess.run(["mkfs.vfat", "-n", "Lraidfat", path] if name == "raidfat" else ["mkfs.ext4", "-q", "-F", "-L", "L" + name, path], check=True, stdout=subprocess.DEVNULL)
    with open(path, "r+b") as f:
        f.truncate(size // 2 if name == "short" else size); put = lambda at, b: (f.seek(at), f.write(b))
        if name == "raid090": put((size & ~65535) - 65536, magic + bytes([0, 0, 0, 0, 90]))
        if name in ("raid10", "raidfat"): put((size // 512 - 16 & ~7) * 512, magic + b"\1")
        if name == "raid11": put(0, magic + b"\1")
        if name == "raid12": put(4096, magic + b"\1")
        if name == "lvm": put(512, b"LABELONE" + b"\1" + bytes(15) + b"LVM2 001")
        if name == "luks2": put(16384, b"SKUL\xba\xbe\0\2")
        if name == "zfs": put(131072 + 5 * 1024, (0xbab10c).to_bytes(8, "little"))
        if name == "ddf": put(size - 512, b"\xde\x11\xde\x11")
        if name == "behind": put(inner + 70000, b"something")
        if name == "udf": put(32769, b"CD001"); put(32769 + 2048 * 2, b"BEA01"); put(32769 + 2048 * 3, b"NSR02")

def elsewhere(folder):
    """An original in any other place, or anything there that may be one, ends what is only for systems without."""
    good = 0; kinds = {"another": lambda p: open(p, "w").write("#!/bin/sh\necho ORIGINAL $1 $2\n"), "program": lambda p: shutil.copy(DEBIAN + "/mount", p), "asks for bproc": lambda p: open(p, "w").write("#!/bin/sh\ncommand -v bproc mount\n"), "names it": lambda p: open(p, "w").write('#!/bin/sh\necho "not bproc mount"\n'), "leads to it": lambda p: open(p, "w").write(f'#!/bin/sh\nexec {folder}/mount "$@"\n'), "unreadable": lambda p: shutil.copy(DEBIAN + "/mount", p)}
    places = ["/usr/local/sbin", "/usr/local/bin", "/run/current-system/sw/bin", "/run/wrappers/bin", "/usr/sbin", "/usr/bin", "/opt/odd place/bin"]; total = 0
    for d in places:
        for kind, make in kinds.items():
            os.makedirs(d, exist_ok=True); p = d + "/mount"; make(p); os.chmod(p, 0o711 if kind == "unreadable" else 0o755); total += 1
            r = subprocess.run(["/usr/bin/unshare", "-m", folder + "/mount", "-v", "/dev/ext4", "/m"], capture_output=True, text=True, env={"PATH": "/nowhere::relative:/opt/odd place/bin"}, stdin=subprocess.DEVNULL, timeout=20); os.unlink(p)
            own = r.stdout.startswith("mount: /dev/ext4 mounted on /m.") and kind not in ("program", "unreadable")
            if kind == "another": own = r.stdout != "ORIGINAL -v /dev/ext4\n"
            if not own and r.returncode in ((0,) if kind in ("program", "unreadable") else (0, 127)): good += 1
            else: print("answered beside an original:", p, kind, r.returncode, r.stdout[:90], r.stderr[:150])
    print(f"originals elsewhere: {good} of {total} right"); PLACES.append(total - good)

PLACES = []; EMPTY = 0

def main():
    global EMPTY
    os.makedirs("/m", exist_ok=True); folder = "/tmp/bproc-disks"; os.makedirs(folder, exist_ok=True)
    for t in ("mount", "umount"):
        if os.path.lexists(f"{folder}/{t}"): os.unlink(f"{folder}/{t}")
        shutil.copy(sys.argv[1], f"{folder}/{t}")
    os.makedirs(DEBIAN, exist_ok=True)
    for t in ("mount", "umount"): os.path.exists(f"/usr/bin/{t}") and shutil.move(f"/usr/bin/{t}", f"{DEBIAN}/{t}")
    for i in range(48): os.path.exists(f"/dev/loop{i}") or os.mknod(f"/dev/loop{i}", 0o60600, os.makedev(7, i))
    names, loops = {}, []
    for k, how in {**MAKE, **TREES}.items():
        f = f"/tmp/disk-{k}"; size = "2M" if k == "fat12" else "300M" if k in ("xfs", "btrfs") else "48M"
        if k in TREES: subprocess.run(f"rm -f {f}; " + how.format(f), shell=True, check=True)
        elif how == "RAID": member(k, f)
        else: subprocess.run(f"rm -f {f}; truncate -s {size} {f}; {how}{'' if how.endswith('=') else ' '}{f if how != 'true' else ''}", shell=True, check=True, stdout=subprocess.DEVNULL)
        l = subprocess.run(["losetup", "-f", "--show", f], capture_output=True, text=True).stdout.strip(); loops.append(l); n = os.stat(l).st_rdev
        # Only under a plain name, as a disk would have.
        os.path.lexists(f"/dev/{k}") and os.unlink(f"/dev/{k}"); os.mknod(f"/dev/{k}", 0o60600, n); names[f"{os.major(n)}:{os.minor(n)}"] = f"/dev/{k}"
        os.unlink(l)
    count = bad = refused = 0
    def one(fstab, steps, danger=False):
        nonlocal count, bad, refused
        a, b = go(DEBIAN, fstab, steps, names), go(folder, fstab, steps, names)
        for x, y in zip(a, b):
            p, q = x.pop("text"), y.pop("text"); had = b[b.index(y) - 1]["table"] if b.index(y) else None
            if y["status"] == 127 and "there is no other" in q and not y["out"] and (had is None or y["table"] == had) and not (had is None and len(y["table"]) > EMPTY): refused += 1; return
            count += 1
            if danger and y is b[-1] and (y["status"] == 0 or x != y): bad += 1; print("should be refused:", x["call"], "   fstab", repr(fstab)[:90], "   status", y["status"], repr(q)[:120], [l for l in y["table"] if " /m/" in l][:3]); return
            if x != y:
                bad += 1; print("different:", x["call"], "   after", [z["call"] for z in a[:a.index(x)]][-3:]); fstab and print("      | " + fstab.replace("\n", "\n      | "))
                for k in ("status", "out", "err"):
                    if x[k] != y[k]: print(f"   {k}: {x[k]!r:.200}\n    and {y[k]!r:.200}")
                print("   says", repr(p)[:160], "\n    and", repr(q)[:160])
                for l in [l for l in x["table"] if l not in y["table"]][:3]: print("   only original:", l[:170])
                for l in [l for l in y["table"] if l not in x["table"]][:3]: print("   only bproc:   ", l[:170])
                if x["table"] != y["table"] and sorted(x["table"]) == sorted(y["table"]): print("   another order")
                return
    EMPTY = len(go(DEBIAN, None, ["mount /nothing"], names)[0]["table"])
    for fstab, steps in ROWS: one(fstab, steps)
    print(f"plain rows: {count - bad} of {count} the same, {refused} refused"); before = refused, bad
    for fstab, steps in DANGER: one(fstab, steps, True)
    print(f"dangerous rows: {refused - before[0]} of {len(DANGER)} refused, {bad - before[1]} not"); elsewhere(folder)
    disk = next((open(f"/sys/class/block/{d}/dev").read().strip() for d in os.listdir("/sys/class/block") if not d.startswith("loop")), "7:0")
    for text in FAKES:
        open("/tmp/fake", "w").write(text.format(disk)); got = []
        for f in (DEBIAN, folder): got.append(subprocess.run(["unshare", "-m", "sh", "-c", f"mount --bind /tmp/fake /proc/$$/mountinfo; exec {f}/mount"], capture_output=True, text=True, env={"PATH": "/usr/bin"}))
        count += 1
        if (got[0].stdout, got[0].returncode) != (got[1].stdout, got[1].returncode): bad += 1; print("different list:", got)
    if len(sys.argv) > 3:
        r = random.Random(int(sys.argv[2])); end = time.time() + float(sys.argv[3]); D = ["/dev/ext4", "/dev/fat32", "/dev/ext3", "LABEL=exlabel", "UUID=ABCD-1234", "t", "u", "/dev/nosuch", "LABEL=no", "/m/b"]; P = ["/m/a", "/m/b", "/m/c", "/m/link", "/m/nodir", "/m/with\\040blank"]
        O = ["defaults", "ro", "rw", "noauto", "nofail", "nosuid", "noexec", "exec", "user", "noatime", "nodev", "x-a.b=1", "_netdev", "auto"]
        while time.time() < end:
            lines = []
            for _ in range(r.randint(1, 5)):
                d = r.choice(D); lines.append(f"{d} {r.choice(P)} {'tmpfs' if d in 'tu' else 'none' if d == '/m/b' else r.choice(['auto', 'auto', 'ext4', 'vfat', 'ext4,vfat'])} {','.join((['bind'] if d == '/m/b' else []) + r.sample(O, r.randint(1, 3)))} 0 0")
            C = lambda: r.choice(["mount -a", "mount -a", "mount -av", f"mount {r.choice(P[:5])}", f"mount {r.choice(D[:8])}", f"umount {r.choice(P[:5])}", f"umount -R {r.choice(P[:5])}", f"umount {r.choice(D[:3] + ['t', 'u'])}", f"mount {r.choice(D[:4])} {r.choice(P[:4])}", f"mount -o {r.choice(O[:7])} {r.choice(P[:4])}"])
            one("\n".join(lines), [C() for _ in range(r.randint(2, 6))])
    for k in names.values(): subprocess.run(["losetup", "-d", k], stderr=subprocess.DEVNULL)
    print(f"{count - bad} of {count} the same, {refused} refused"); return bad + sum(PLACES) > 0

if __name__ == "__main__": inner(sys.argv[2]) if sys.argv[1:2] == ["--inner"] else sys.exit(main())
