import json
import os
import random
from collections import Counter

STAT_RU = {"strength": "Сила", "agility": "Ловкость", "charisma": "Харизма"}
POTION_HEAL = 15


def as_list(x):
    if x is None:
        return []
    return x if isinstance(x, list) else [x]


class Engine:
    """Игровая логика без привязки к интерфейсу. UI вызывает view() и действия."""

    def __init__(self, base_dir, save_path):
        self.save_path = save_path
        with open(os.path.join(base_dir, "story.json"), encoding="utf-8") as f:
            self.story = json.load(f)
        self.mode = "menu"
        self.scene_id = None
        self.player = None
        self.enemy = None
        self.log = []
        self.msg = ""
        self.menu_msg = ""
        self.turn = 0
        self.stunned = False

    # ---------- старт / сохранения ----------
    def has_save(self):
        return os.path.exists(self.save_path)

    def to_menu(self):
        self.mode = "menu"
        self.msg = ""

    def to_class_select(self):
        self.menu_msg = ""
        self.mode = "class_select"

    def new_game(self, cls_key):
        p = json.loads(json.dumps(self.story["player_base"]))
        cls = json.loads(json.dumps(self.story["classes"][cls_key]))
        cls.pop("desc", None)
        p.update(cls)
        p["max_hp"] = p["hp"]
        p["cls"] = cls_key
        self.player = p
        self.msg = ""
        self.go(self.story["start"])

    def load_game(self):
        try:
            with open(self.save_path, encoding="utf-8") as f:
                data = json.load(f)
            p = data["player"]
            for key in ("level", "xp", "skill", "armor", "agility", "max_hp"):
                if key not in p:
                    raise KeyError(key)
            if data["scene"] not in self.story["scenes"]:
                raise KeyError("scene")
            self.player = p
            self.msg = ""
            self.go(data["scene"], entering=False)
        except Exception:
            if os.path.exists(self.save_path):
                os.remove(self.save_path)
            self.menu_msg = "Старое сохранение несовместимо, начни новую игру."
            self.mode = "menu"

    def save_game(self):
        try:
            with open(self.save_path, "w", encoding="utf-8") as f:
                json.dump({"scene": self.scene_id, "player": self.player},
                          f, ensure_ascii=False)
        except OSError:
            pass

    # ---------- переходы и награды ----------
    def go(self, scene_id, entering=True):
        self.scene_id = scene_id
        sc = self.story["scenes"][scene_id]
        if entering:
            self.apply_reward(sc, scene_id)
        if sc.get("end"):
            self.mode = "end"
            if not sc.get("keep_save") and os.path.exists(self.save_path):
                os.remove(self.save_path)
            return
        if "fight" in sc:
            self.mode = "fight"
            self.enemy = dict(self.story["enemies"][sc["fight"]])
            self.enemy["max_hp"] = self.enemy["hp"]
            self.log = [sc["text"]]
            self.turn = 0
            self.stunned = False
            self.player["skill_cd"] = 0
        else:
            self.mode = "scene"
        self.save_game()

    def add_msg(self, text):
        if text:
            self.msg = (self.msg + " " + text).strip()

    def give_xp(self, amount):
        p = self.player
        out = []
        p["xp"] += amount
        while p["xp"] >= 20 * p["level"]:
            p["xp"] -= 20 * p["level"]
            p["level"] += 1
            p["max_hp"] += 5
            p["attack"] += 1
            p["hp"] = min(p["max_hp"], p["hp"] + 10)
            out.append(f"Новый уровень: {p['level']}!")
        return out

    def apply_reward(self, sc, sid):
        r = sc.get("reward")
        if not r:
            return
        p = self.player
        key = "got_" + sid
        if r.get("once"):
            if key in p["flags"]:
                return
            p["flags"].append(key)
        parts = []
        if r.get("gold"):
            p["gold"] += r["gold"]
            parts.append(f"+{r['gold']} золота.")
        if r.get("heal"):
            p["hp"] = min(p["max_hp"], p["hp"] + r["heal"])
            parts.append("Силы восстановлены.")
        if r.get("give"):
            p["items"].append(r["give"])
            parts.append(f"Получено: {r['give']}.")
        for fl in as_list(r.get("flag")):
            if fl not in p["flags"]:
                p["flags"].append(fl)
        if r.get("xp"):
            parts.append(f"+{r['xp']} опыта.")
            parts += self.give_xp(r["xp"])
        self.add_msg(" ".join(parts))

    # ---------- выборы ----------
    def visible(self, c):
        p = self.player
        if c.get("hide_if_has") and c["hide_if_has"] in p["items"]:
            return False
        if c.get("hide_if_flag") and c["hide_if_flag"] in p["flags"]:
            return False
        if c.get("show_if_flag") and c["show_if_flag"] not in p["flags"]:
            return False
        return True

    def choices(self):
        sc = self.story["scenes"][self.scene_id]
        return [c for c in sc.get("choices", []) if self.visible(c)]

    def lock_reason(self, c):
        p = self.player
        for stat, val in c.get("need", {}).items():
            if p[stat] < val:
                return f"Не хватает: {STAT_RU[stat]} {val}"
        if c.get("need_item") and c["need_item"] not in p["items"]:
            return f"Нужен предмет: {c['need_item']}"
        if c.get("need_flag") and c["need_flag"] not in p["flags"]:
            return c.get("need_msg", "Условие не выполнено")
        if p["gold"] < c.get("cost", 0):
            return "Не хватает золота"
        return ""

    def choose(self, c):
        p = self.player
        self.msg = ""
        why = self.lock_reason(c)
        if why:
            self.msg = why
            return
        p["gold"] -= c.get("cost", 0)
        if "give" in c:
            p["items"].append(c["give"])
            self.add_msg(f"Получено: {c['give']}.")
        p["attack"] += c.get("bonus_attack", 0)
        p["armor"] += c.get("bonus_armor", 0)
        if "heal" in c:
            p["hp"] = min(p["max_hp"], p["hp"] + c["heal"])
            self.add_msg("Силы восстановлены.")
        if c.get("set_flag") and c["set_flag"] not in p["flags"]:
            p["flags"].append(c["set_flag"])
        if "roll" in c:
            r = c["roll"]
            d = random.randint(1, 6)
            total = d + p[r["stat"]]
            ok = total >= r["dc"]
            self.add_msg(f"Бросок ({STAT_RU[r['stat']]}): {d}+{p[r['stat']]}={total} "
                         f"против {r['dc']}: {'успех' if ok else 'провал'}.")
            self.go(r["success"] if ok else r["fail"])
        else:
            self.go(c["goto"])

    # ---------- бой ----------
    def fight_action(self, act):
        p, e = self.player, self.enemy
        sc = self.story["scenes"][self.scene_id]
        defending = False

        if act == "flee":
            if random.random() < 0.5:
                self.msg = "Тебе удалось сбежать."
                self.go(sc["flee"])
                return
            self.log.append("Сбежать не удалось!")
        elif act == "attack":
            dmg = max(random.randint(p["attack"] - 2, p["attack"] + 2), 1)
            e["hp"] -= dmg
            self.log.append(f"Ты наносишь {dmg} урона.")
        elif act == "skill":
            if p["skill_cd"] > 0:
                return
            sk = p["skill"]
            dmg = max(1, int(random.randint(p["attack"] - 1, p["attack"] + 2) * sk["mult"]))
            e["hp"] -= dmg
            self.log.append(f"{sk['name']}: {dmg} урона!")
            if sk.get("stun") and e["hp"] > 0:
                self.stunned = True
                self.log.append(f"{e['name']} оглушён.")
            p["skill_cd"] = sk["cd"]
        elif act == "defend":
            defending = True
            self.log.append("Ты поднимаешь защиту.")
        elif act == "potion":
            if "зелье" not in p["items"]:
                return
            p["items"].remove("зелье")
            p["hp"] = min(p["max_hp"], p["hp"] + POTION_HEAL)
            self.log.append(f"Ты выпиваешь зелье: +{POTION_HEAL} HP.")

        if act != "skill" and p["skill_cd"] > 0:
            p["skill_cd"] -= 1

        if e["hp"] <= 0:
            self.victory()
            return

        if self.stunned:
            self.stunned = False
            self.log.append(f"{e['name']} пропускает ход.")
        else:
            self.turn += 1
            he = e.get("heavy_every")
            heavy = bool(he) and self.turn % he == 0
            dmg = random.randint(e["attack"] - 2, e["attack"] + 2)
            if heavy:
                dmg *= 2
            dmg -= p["armor"]
            if defending:
                dmg //= 2
            dmg = max(dmg, 0 if defending else 1)
            p["hp"] -= dmg
            prefix = "Тяжёлый удар! " if heavy else ""
            self.log.append(f"{prefix}{e['name']} наносит тебе {dmg} урона.")
            if he and (self.turn + 1) % he == 0:
                self.log.append(f"{e['name']} замахивается для мощного удара! Лучше защититься.")

        if p["hp"] <= 0:
            self.msg = ""
            self.go(sc["lose"])

    def victory(self):
        p, e = self.player, self.enemy
        sc = self.story["scenes"][self.scene_id]
        xp, gold = e.get("xp", 0), e.get("gold", 0)
        p["gold"] += gold
        parts = [f"Победа! {e['name']} повержен. +{xp} опыта, +{gold} золота."]
        parts += self.give_xp(xp)
        self.msg = " ".join(parts)
        self.go(sc["win"])

    # ---------- описание экрана для интерфейса ----------
    @staticmethod
    def entry(label, action, enabled=True, locked=False):
        return {"label": label, "action": action, "enabled": enabled, "locked": locked}

    def stats_text(self):
        p = self.player
        items = Counter(p["items"])
        item_s = ", ".join(f"{k} x{v}" if v > 1 else k for k, v in items.items())
        s1 = (f"{p['name']} ур.{p['level']} (опыт {p['xp']}/{20 * p['level']})  "
              f"HP {p['hp']}/{p['max_hp']}  Атака {p['attack']}  "
              f"Броня {p['armor']}  Золото {p['gold']}")
        s2 = (f"Сила {p['strength']}  Ловкость {p['agility']}  "
              f"Харизма {p['charisma']}  Предметы: {item_s or 'нет'}")
        return s1 + "\n" + s2

    def view(self):
        v = {"mode": self.mode, "image": "menu.png", "stats": None, "title": None,
             "lines": [], "entries": [], "cols": 1, "enemy": None, "tail": False}
        E = self.entry

        if self.mode == "menu":
            v["title"] = "Aboba RPG"
            if self.menu_msg:
                v["lines"].append(self.menu_msg)
            v["entries"].append(E("Новая игра", self.to_class_select))
            if self.has_save():
                v["entries"].append(E("Продолжить", self.load_game))
            return v

        if self.mode == "class_select":
            v["lines"] = ["Выбери класс:", ""]
            for key, cls in self.story["classes"].items():
                v["lines"].append(f"{cls['name']}: {cls['desc']}")
                v["entries"].append(E(cls["name"], (lambda k=key: self.new_game(k))))
            v["entries"].append(E("Назад", self.to_menu))
            return v

        sc = self.story["scenes"][self.scene_id]
        v["image"] = sc.get("image", f"{self.scene_id}.png")
        v["stats"] = self.stats_text()

        if self.mode == "scene":
            v["lines"] = [sc["text"]]
            if self.msg:
                v["lines"] += ["", self.msg]
            for c in self.choices():
                v["entries"].append(E(c["text"], (lambda c=c: self.choose(c)),
                                      True, bool(self.lock_reason(c))))
        elif self.mode == "fight":
            p, e = self.player, self.enemy
            v["cols"] = 2
            v["tail"] = True
            v["enemy"] = (e["name"], max(0, e["hp"]), e["max_hp"])
            v["lines"] = self.log[-12:]
            sk, cd = p["skill"], p["skill_cd"]
            n_pot = p["items"].count("зелье")
            v["entries"] = [
                E("Атаковать", lambda: self.fight_action("attack")),
                E(sk["name"] + (f" ({cd})" if cd > 0 else ""),
                  lambda: self.fight_action("skill"), cd == 0),
                E("Защита", lambda: self.fight_action("defend")),
                E(f"Зелье ({n_pot})", lambda: self.fight_action("potion"), n_pot > 0),
            ]
            if sc.get("flee"):
                v["entries"].append(E("Бежать", lambda: self.fight_action("flee")))
        else:  # end
            if sc.get("ending"):
                v["title"] = sc["ending"]
            v["lines"] = [sc["text"]]
            v["entries"].append(E("В меню", self.to_menu))
        return v
