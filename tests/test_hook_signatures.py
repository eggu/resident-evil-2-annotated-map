"""Exercise the actual DLL entry point against the native map hook sites.

RE2_STEAM_DUMPS (optional): a folder with the unpacked Steam memory dumps LeonU.bin ... ClaireS.bin
(tools/steam_layouts.py). Each image must select its own layout and no other.
"""
import os
import re
from pathlib import Path

source = Path(__file__).with_name("test_native-v6.4.py")
exec(source.read_text().split("# ---- harness end", 1)[0])

entry = 0x10000000 + struct.unpack_from("<I", di, o + 16)[0]
sites = {0x4fa552: 5, 0x4fb60b: 5, 0x4fb7e7: 5, 0x4faf3f: 5, 0x4fb4e6: 6}
original = {site: bytes(u.mem_read(site, length)) for site, length in sites.items()}
gog_image = bytes(u.mem_read(0x400000, 0x160000))
protections = {}
fail_protect = None
unreadable = None
hd_type = 0x1000000
game_type = 0x1000000
hd_base = 0x30000000
hd_loaded = True
u.mem_map(hd_base, 0x100000)


def query(address, output, size):
    page = address & ~0xfff
    if page == unreadable:
        return 0
    if hd_base <= address < hd_base + 0x100000:
        if not hd_loaded: return 0
        owner, kind = hd_base, hd_type
    elif 0x400000 <= address < 0x400000 + len(gi):
        owner, kind = 0x400000, game_type
    elif 0x10000000 <= address < 0x10000000 + len(di):
        owner, kind = 0x10000000, 0x1000000
    else:
        return 0
    u.mem_write(output, struct.pack("<7I", page, owner, 0x20, 0x1000, 0x1000,
                                   protections.get(page, 0x20), kind))
    return size


def protect(address, size, mode, output):
    if address == fail_protect:
        return 0
    page = address & ~0xfff
    u.mem_write(output, struct.pack("<I", protections.get(page, 0x20)))
    protections[page] = mode
    return 1


def filename(module, output, size):
    u.mem_write(output, b"C:\\RE2.AnnotatedMap.asi\0")
    return 22


apis = {
    "GetModuleHandleW": (1, lambda name: (hd_base if hd_loaded else 0) if name else 0x400000),
    "DisableThreadLibraryCalls": (1, lambda *_: 1),
    "GetModuleFileNameA": (3, filename),
    "CreateFileA": (7, lambda *_: 0xffffffff),
    "VirtualQuery": (3, query),
    "VirtualProtect": (4, protect),
    "FlushInstructionCache": (3, lambda *_: 1),
    "GetCurrentProcess": (0, lambda: 0xffffffff),
    "GetPrivateProfileIntA": (4, lambda s, k, default, f: default),
    "GetPrivateProfileStringA": (6, lambda *_: 0),
    "GetFileAttributesA": (1, lambda *_: 0xffffffff),
    "CreateThread": (6, lambda *_: 1),  # the deferred installer is driven below through KeyMapTestInstall
}
handlers = {}
p = imp
while struct.unpack_from("<I", di, p + 12)[0]:
    lookup, _, _, _, iat = struct.unpack_from("<5I", di, p)
    i = 0
    while (hint := struct.unpack_from("<I", di, lookup + 4 * i)[0]):
        name = di[hint + 2:di.index(0, hint + 2)].decode()
        stub = 0x25000010 + 4 * len(handlers)
        handlers[stub] = name
        u.mem_write(iat + 0x10000000 + 4 * i, struct.pack("<I", stub))
        u.mem_write(stub, b"\x90\xc3")
        i += 1
    p += 20


def syscall(uc, address, size, _):
    if address not in handlers:
        return
    name = handlers[address]
    esp = uc.reg_read(UC_X86_REG_ESP)
    if name == "lstrcpyA":
        dest, src = struct.unpack("<2I", uc.mem_read(esp + 4, 8))
        content = bytearray()
        while (char := uc.mem_read(src + len(content), 1)) != b"\0":
            content.extend(char)
        uc.mem_write(dest, bytes(content) + b"\0")
        count, result = 2, dest
    elif name == "lstrcmpiA":
        count, result = 2, 1
    else:
        count, handler = apis[name]
        result = handler(*struct.unpack("<" + "I" * count, uc.mem_read(esp + 4, 4 * count)))
    ret = uc.mem_read(esp, 4)
    uc.mem_write(esp + 4 * count, bytes(ret))
    uc.reg_write(UC_X86_REG_ESP, esp + 4 * count)
    uc.reg_write(UC_X86_REG_EAX, result)


u.hook_add(UC_HOOK_CODE, syscall, begin=min(handlers), end=max(handlers))


def attach():
    before = dict(protections)
    u.mem_write(0x20008000, struct.pack("<4I", 0x20000100, 0x10000000, 1, 0))
    u.reg_write(UC_X86_REG_ESP, 0x20008000)
    u.emu_start(entry, 0x20000100, count=1000000)
    assert u.reg_read(UC_X86_REG_ESP) == 0x20008010
    assert all(mode == before.get(page, 0x20) for page, mode in protections.items())


def assert_untouched():
    assert all(u.mem_read(site, len(code)) == code for site, code in original.items())


# Corruption in a target or either branch must leave every patch site alone.
for address in (0x4fa990, 0x440280, 0x503170, 0x4fa465):
    old = bytes(u.mem_read(address, 1))
    u.mem_write(address, bytes([old[0] ^ 1]))
    attach()
    assert_untouched()
    u.mem_write(address, old)

unreadable = 0x4fa000
attach()
assert_untouched()
unreadable = None

fail_protect = 0x4fb4e6
attach()
assert_untouched()
fail_protect = None

attach()
for site, code in original.items():
    patch = u.mem_read(site, len(code))
    assert patch != code, f"map hook missing at {site:#x}"
    target = site + 5 + struct.unpack_from("<i", patch, 1)[0]
    if site == 0x4fb4e6:
        assert patch[0] == 0xe9 and target == 0x4fb5aa and patch[5] == 0x90
    else:
        assert patch[0] == 0xe8 and 0x10000000 <= target < 0x11000000


def table(name):
    body = Path(__file__).with_name("layouts.h").read_text().split(f"{name}_addrs[]={{")[1].split("};")[0]
    return {int(k, 16): int(v, 16) for k, v in re.findall(r"\{0x(\w+),0x(\w+)\}", body)}


def reset_image():
    u.mem_write(0x400000, gog_image)
    protections.clear()


def redirect(site, target, opcode=0xe9):
    u.mem_write(site, bytes([opcode]) + struct.pack("<i", target - site - 5))


def changed_callback(site, target):
    redirect(site, target, 0xe8)


hd_target = hd_base + 0x12340  # deliberately independent of a mod version's RVA/prologue
u.mem_write(hd_target, bytes.fromhex("31c0c3") + b"\x90" * 32)

# Every checked function entry can be detoured by another loaded module.
function_checks = [(0x4fa990, 28), (0x440280, 14), (0x503170, 9)]
for address, length in function_checks:
    reset_image()
    redirect(address, hd_target)
    attach()
    assert all(u.mem_read(site, len(code)) != code for site, code in original.items())
    assert bytes(u.mem_read(address, 5))[0] == 0xe9

# Near, short and IAT-indirect thunks work without pinning a module name or hook body.
for kind in ("near", "short", "indirect", "same-image"):
    reset_image()
    redirect(0x440280, hd_target)
    u.mem_write(hd_target, b"\x90" * 64)
    if kind == "near": redirect(hd_target, hd_target + 32)
    elif kind == "short": u.mem_write(hd_target, b"\xeb\x1e")
    elif kind == "indirect":
        u.mem_write(hd_target, b"\xff\x25" + struct.pack("<I", hd_base + 0x80000))
        u.mem_write(hd_base + 0x80000, struct.pack("<I", hd_target + 32))
    else:
        u.mem_write(0x450000, gog_image[0x40280:0x40280 + 14])
        redirect(0x440280, 0x450000)
    attach()
    assert bytes(u.mem_read(0x4fa552, 5)) != original[0x4fa552], kind

for case in ("missing module", "private destination", "non-executable", "unreadable", "loop", "bad indirect slot", "null target", "bad same-image body"):
    reset_image()
    redirect(0x440280, hd_target)
    u.mem_write(hd_target, b"\x90" * 64)
    hd_loaded = case != "missing module"
    hd_type = 0x20000 if case == "private destination" else 0x1000000
    if case == "non-executable": protections[hd_target & ~0xfff] = 4
    if case == "unreadable": unreadable = hd_target & ~0xfff
    if case == "loop": redirect(hd_target, hd_target)
    if case == "bad indirect slot": u.mem_write(hd_target, b"\xff\x25" + struct.pack("<I", 0x35000000))
    if case == "null target": redirect(0x440280, 0)
    if case == "bad same-image body":
        redirect(0x440280, 0x450000)
        u.mem_write(0x450000, b"\x90" * 32)
    attach()
    assert_untouched()
    unreadable = None
    hd_loaded, hd_type = True, 0x1000000

# Each changed CALL is retained, including the fill callback; repeated installation must not recurse.
reset_image()
u.mem_write(hd_target, b"\x90" * 64)
callbacks = [hd_target + 8 * n for n in range(4)]
for site, target in zip(list(sites)[:4], callbacks): changed_callback(site, target)
attach()
assert [call("KeyMapTestOriginalCall", n) for n in range(4)] == callbacks
assert call("KeyMapTestInstall") == 0
assert [call("KeyMapTestOriginalCall", n) for n in range(4)] == callbacks

# Rewritten conditions/displacements and an existing JMP retain their branch destinations.
for opcode in (b"\x0f\x85", b"\xe9"):
    reset_image()
    for site in (0x4fb4e6, 0x4fa465):
        target = 0x450000
        code = opcode + struct.pack("<i", target - site - len(opcode) - 4)
        u.mem_write(site, code + (b"\x90" if len(opcode) == 1 else b""))
    attach()
    patched = bytes(u.mem_read(0x4fb4e6, 6))
    assert 0x4fb4eb + struct.unpack_from("<i", patched, 1)[0] == 0x450000
    floor = bytes(u.mem_read(0x4fa465, 6))
    u.mem_write(0x4ed950, b"\xc3")  # sound is irrelevant to the actual zoom/branch test
    for key in (0x1000, 0, 0x1000, 0):
        u.mem_write(0x988608, struct.pack("<I", key))
        call("KeyMapTestZoomInput")
        if key and call("KeyMapTestZoomState"):
            off = bytes(u.mem_read(0x4fa465, 6))
            assert off[0] == 0xe9 and 0x4fa46a + struct.unpack_from("<i", off, 1)[0] == 0x450000
    assert bytes(u.mem_read(0x4fa465, 6)) == floor

# The surrounding fill ABI, direct CALL opcodes and branch instruction widths still matter.
for address in (0x4fa552, 0x4fb60b, 0x4fb7e7, 0x4faf38, 0x4faf3f, 0x4faf44, 0x4fb4e6):
    reset_image()
    old = bytes(u.mem_read(address, 1))
    u.mem_write(address, bytes([old[0] ^ 1]))
    before = {site: bytes(u.mem_read(site, len(code))) for site, code in original.items()}
    attach()
    assert all(bytes(u.mem_read(site, len(code))) == code for site, code in before.items()), hex(address)

for address in (0x4fa552, 0x4fb60b, 0x4fb7e7, 0x4faf3f, 0x4fb4e6, 0x4fa465):
    reset_image()
    offset = 2 if address in (0x4fb4e6, 0x4fa465) else 1
    u.mem_write(address + offset, struct.pack("<i", -address - offset - 4))
    before = {site: bytes(u.mem_read(site, len(code))) for site, code in original.items()}
    attach()
    assert all(bytes(u.mem_read(site, len(code))) == code for site, code in before.items()), hex(address)

# Steam unpackers may use private pages for the game image itself.
reset_image()
game_type = 0x20000
attach()
assert bytes(u.mem_read(0x4fa552, 5)) != original[0x4fa552]
game_type = 0x1000000
print("PASS flexible functions, CALL chaining, branches, zoom restoration and rejection cases")
reset_image()

LAYOUTS = ["GOG"] + [f"{who}{lang}" for lang in "UJFGIS" for who in ("Leon", "Claire")]
layout_text = Path(__file__).with_name("layouts.h").read_text()
for index, name in enumerate(LAYOUTS[1:], 1):
    image = bytearray(0x160000)
    body = layout_text.split(f"{name}_checks[]={{")[1].split("};")[0]
    checks = []
    for va, length, encoded in re.findall(r'\{(0x[0-9a-f]+),(\d+),"([^" ]+)"\}', body):
        start = int(va, 16) - 0x400000
        code = bytes.fromhex(encoded.replace("\\x", ""))
        assert len(code) == int(length)
        image[start:start + len(code)] = code
        checks.append((int(va, 16), code))
    u.mem_write(0x400000, bytes(image))
    protections.clear()
    assert [call("KeyMapTestLayoutMatches", n) for n in range(len(LAYOUTS))] == [int(n == index) for n in range(len(LAYOUTS))], name
    assert call("KeyMapTestInstall") == index, name
    u.mem_write(0x400000, bytes(image))
    u.mem_write(hd_target, b"\x90" * 64)
    for va, code in checks:
        if len(code) == 5 and code[0] == 0xe8:
            changed_callback(va, hd_target)
        elif len(code) == 6 and code[0] == 0x0f:
            u.mem_write(va, b"\x0f\x85" + struct.pack("<i", hd_target - va - 6))
        elif len(code) >= 12 and code[7] == 0xe8:
            changed_callback(va + 7, hd_target)
        else:
            redirect(va, hd_target)
    protections.clear()
    assert [call("KeyMapTestLayoutMatches", n) for n in range(len(LAYOUTS))] == [int(n == index) for n in range(len(LAYOUTS))], name
    assert call("KeyMapTestInstall") == index, name
    assert [call("KeyMapTestOriginalCall", n) for n in range(4)] == [hd_target] * 4, name
    print("PASS synthetic native + modified layout", name)
u.mem_write(0x400000, gog_image)

dumps = os.environ.get("RE2_STEAM_DUMPS")
if dumps:
    for index, name in enumerate(LAYOUTS):
        image = gog_image if name == "GOG" else (Path(dumps) / f"{name}.bin").read_bytes()[:0x160000]
        u.mem_write(0x400000, image)
        protections.clear()
        assert [call("KeyMapTestLayoutMatches", n) for n in range(len(LAYOUTS))] == [int(n == index) for n in range(len(LAYOUTS))], name
        assert call("KeyMapTestInstall") == index, name
        assert all(mode == 0x20 for mode in protections.values())
        va = (lambda key: key) if name == "GOG" else table(name).__getitem__
        for key in (0x4fa552, 0x4fb60b, 0x4fb7e7, 0x4faf3f, 0x4fb4e6):
            patch = u.mem_read(va(key), 6)
            target = va(key) + 5 + struct.unpack_from("<i", patch, 1)[0]
            if key == 0x4fb4e6:
                assert patch[0] == 0xe9 and target == va(0x4fb5aa) and patch[5] == 0x90, name
            else:
                assert patch[0] == 0xe8 and 0x10000000 <= target < 0x11000000, (name, hex(key))
        print("PASS layout", name)
    u.mem_write(0x400000, gog_image)
