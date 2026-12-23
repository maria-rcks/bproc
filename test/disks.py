#!/usr/bin/env python3
"""What bproc does with disks, fstab and the mount table where there is no original, beside the original.

usage: disks.py BPROC [SEED SECONDS]      as root in a throwaway privileged container with loop devices

bproc acts as if it were alone (BPROC_ALONE=1). After every command the status, the output and the mount table
have to be the same. Texts of errors may differ, but not whether there is one.
"""
import json, os, random, re, shlex, shutil, subprocess, sys, time

MAKE = {"ext2": "mkfs.ext2 -q -F -L two", "ext3": "mkfs.ext3 -q -F -L three", "ext4": "mkfs.ext4 -q -F -L exlabel -U 11111111-2222-3333-4444-555555555555", "ext4bare": "mkfs.ext4 -q -F -O ^has_journal,^extent,^64bit,^metadata_csum,^flex_bg,^huge_file,^dir_nlink,^extra_isize",
        "fat12": "mkfs.vfat -F 12 -n TWELVE", "fat16": "mkfs.vfat -F 16 -n SIXTEEN -i ABCD1234", "fat32": "mkfs.vfat -F 32 -n 'FAT LABEL' -i 1234ABCD", "fatnone": "mkfs.vfat -F 32", "exfat": "mkfs.exfat -q -L Exlab", "xfs": "mkfs.xfs -q -f -L xlab", "btrfs": "mkfs.btrfs -q -f -L blab",
        "swap": "mkswap -q", "empty": "true", "luks": "printf 'LUKS\\272\\276' | dd conv=notrunc status=none of=", "zeros": "printf x | dd conv=notrunc status=none bs=1 seek=510 of="}
TREES = {"squashfs": "mksquashfs /etc/default {} -quiet -no-progress >/dev/null", "iso": "genisoimage -quiet -V ISOLAB -o {} /etc/default"}
STD = """/dev/ext4 /m/a ext4 noatime,errors=remount-ro 0 1
tmp /m/b tmpfs size=1m,nosuid,x-foo=bar,noauto 0 0
LABEL=exlabel /m/e auto noauto,ro 0 2
UUID=1234-ABCD /m/c vfat ro 0 2
swapdev none swap sw 0 0
/m/a /m/d none bind 0 0"""
ROWS = [(None, [f"mount /dev/{k} /m/a", "umount /m/a", f"mount -t auto /dev/{k} /m/a"]) for k in [*MAKE, *TREES]]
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

FAKES = ["24 1 {} / / rw,relatime - ext4 /dev/root rw\n25 24 0:5 / /dev rw,nosuid - devtmpfs devtmpfs rw\n", "24 1 7:0 / / rw - ext4 /dev/loop0 rw\n26 1 0:5 / /x//deleted rw - tmpfs none rw\n27 1 0:6 /sub /y rw shared:1 - btrfs /dev/zz rw,subvol=/sub\n", "24 1 99:99 / / rw - ext4 /dev/root rw\n"]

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
    run("/usr/bin/mount", "--make-rprivate", "/"); run("/usr/bin/mount", "-t", "tmpfs", "test", "/m"); run("/usr/bin/mount", "-t", "tmpfs", "run", "/run")
    for d in ("a", "b", "c", "d", "e", "ab", "with blank"): os.makedirs("/m/" + d)
    for f in "fg": open("/m/" + f, "w").write(f)
    os.symlink("/m/a", "/m/link"); open("/m/.fstab", "w").write((fstab or "") + "\n"); run("/usr/bin/mount", "--bind", "/m/.fstab", "/etc/fstab")
    for step in steps:
        words = shlex.split(step); quiet = "2>/dev/null" in words; words = [w for w in words if w != "2>/dev/null"]
        if words[0] == "cd": os.chdir(words[1]); continue
        if words[0] == "mkdir": os.makedirs(words[1], exist_ok=True); continue
        r = subprocess.run(words, executable=f"{folder}/{words[0]}", capture_output=True, text=True, stdin=subprocess.DEVNULL, env={"PATH": "/usr/bin", "BPROC_ALONE": "1"})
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

def main():
    os.makedirs("/m", exist_ok=True); folder = "/tmp/bproc-disks"; os.makedirs(folder, exist_ok=True)
    for t in ("mount", "umount"):
        if os.path.lexists(f"{folder}/{t}"): os.unlink(f"{folder}/{t}")
        shutil.copy(sys.argv[1], f"{folder}/{t}")
    for i in range(48): os.path.exists(f"/dev/loop{i}") or os.mknod(f"/dev/loop{i}", 0o60600, os.makedev(7, i))
    names, loops = {}, []
    for k, how in {**MAKE, **TREES}.items():
        f = f"/tmp/disk-{k}"; size = "2M" if k == "fat12" else "300M" if k in ("xfs", "btrfs") else "48M"
        if k in TREES: subprocess.run(f"rm -f {f}; " + how.format(f), shell=True, check=True)
        else: subprocess.run(f"rm -f {f}; truncate -s {size} {f}; {how}{'' if how.endswith('=') else ' '}{f if how != 'true' else ''}", shell=True, check=True, stdout=subprocess.DEVNULL)
        l = subprocess.run(["losetup", "-f", "--show", f], capture_output=True, text=True).stdout.strip(); loops.append(l); n = os.stat(l).st_rdev
        # Only under a plain name, as a disk would have.
        os.path.lexists(f"/dev/{k}") and os.unlink(f"/dev/{k}"); os.mknod(f"/dev/{k}", 0o60600, n); names[f"{os.major(n)}:{os.minor(n)}"] = f"/dev/{k}"
        os.unlink(l)
    count = bad = 0
    def one(fstab, steps):
        nonlocal count, bad
        a, b = go("/usr/bin", fstab, steps, names), go(folder, fstab, steps, names)
        for x, y in zip(a, b):
            count += 1; p, q = x.pop("text"), y.pop("text")
            if x != y:
                bad += 1; print("different:", x["call"], "   after", [z["call"] for z in a[:a.index(x)]][-3:]); fstab and print("      | " + fstab.replace("\n", "\n      | "))
                for k in ("status", "out", "err"):
                    if x[k] != y[k]: print(f"   {k}: {x[k]!r:.200}\n    and {y[k]!r:.200}")
                print("   says", repr(p)[:160], "\n    and", repr(q)[:160])
                for l in [l for l in x["table"] if l not in y["table"]][:3]: print("   only original:", l[:170])
                for l in [l for l in y["table"] if l not in x["table"]][:3]: print("   only bproc:   ", l[:170])
                if x["table"] != y["table"] and sorted(x["table"]) == sorted(y["table"]): print("   another order")
                return
    for fstab, steps in ROWS: one(fstab, steps)
    disk = next((open(f"/sys/class/block/{d}/dev").read().strip() for d in os.listdir("/sys/class/block") if not d.startswith("loop")), "7:0")
    for text in FAKES:
        open("/tmp/fake", "w").write(text.format(disk)); got = []
        for f in ("/usr/bin", folder): got.append(subprocess.run(["unshare", "-m", "sh", "-c", f"mount --bind /tmp/fake /proc/$$/mountinfo; exec {f}/mount"], capture_output=True, text=True, env={"PATH": "/usr/bin", "BPROC_ALONE": "1"}))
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
    print(f"{count - bad} of {count} the same"); return bad > 0

if __name__ == "__main__": inner(sys.argv[2]) if sys.argv[1:2] == ["--inner"] else sys.exit(main())
