import os

BASE = os.path.dirname(os.path.abspath(__file__))
IMAGES = os.path.join(BASE, "images")


def real_ext(head):
    if head.startswith(b"\x89PNG"):
        return ".png"
    if head.startswith(b"\xff\xd8"):
        return ".jpg"
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return ".webp"
    return None


def main():
    if not os.path.isdir(IMAGES):
        print("Папка images не найдена рядом со скриптом.")
        return
    for fn in sorted(os.listdir(IMAGES)):
        path = os.path.join(IMAGES, fn)
        stem, ext = os.path.splitext(fn)
        with open(path, "rb") as f:
            head = f.read(16)
        want = real_ext(head)
        if want is None:
            print(f"[?] {fn}: неизвестный формат, оставляю как есть")
        elif want != ext.lower():
            new = os.path.join(IMAGES, stem + want)
            os.rename(path, new)
            print(f"[исправлено] {fn} -> {stem + want}")
        else:
            print(f"[ок] {fn}")


if __name__ == "__main__":
    main()
