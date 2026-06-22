from datetime import datetime, date
import json
from typing import List, Dict, Optional

DATA_PATH = "diary_data.json"


class Diary:
    def __init__(self, path: str = DATA_PATH):
        self.path = path
        self._data = {"books": []}
        self._load()

    def _load(self):
        try:
            with open(self.path, "r", encoding="utf-8") as f:
                self._data = json.load(f)
        except FileNotFoundError:
            self._save()
        except Exception:
            # if file corrupted, reset to empty
            self._data = {"books": []}
            self._save()

    def _save(self):
        with open(self.path, "w", encoding="utf-8") as f:
            json.dump(self._data, f, ensure_ascii=False, indent=2)

    def list_books(self) -> List[Dict]:
        return self._data.get("books", [])

    def find_book(self, title: str) -> Optional[Dict]:
        for b in self._data["books"]:
            if b["title"].lower() == title.lower():
                return b
        return None

    def add_book(self, title: str, total_pages: Optional[int]) -> bool:
        if self.find_book(title):
            return False
        book = {
            "title": title,
            "total_pages": total_pages,
            "status": "plan",
            "rating": None,
            "logs": [],
            "created": date.today().isoformat()
        }
        self._data["books"].append(book)
        self._save()
        return True

    def set_rating(self, title: str, rating: Optional[int]) -> bool:
        book = self.find_book(title)
        if not book:
            return False
        if rating is None:
            book["rating"] = None
        else:
            book["rating"] = int(rating)
        self._save()
        return True

    def edit_title(self, old_title: str, new_title: str) -> bool:
        book = self.find_book(old_title)
        if not book:
            return False
        if self.find_book(new_title):
            return False
        book["title"] = new_title
        self._save()
        return True

    def set_total_pages(self, title: str, total_pages: Optional[int]) -> bool:
        book = self.find_book(title)
        if not book:
            return False
        # prevent setting total_pages less than already read pages
        try:
            if total_pages is not None:
                total_pages = int(total_pages)
        except Exception:
            return False
        current_read = self.get_pages_read(book)
        if total_pages is not None and total_pages < current_read:
            return False
        book["total_pages"] = total_pages
        # if now complete, update status
        if book.get("total_pages") is not None and self.get_pages_read(book) >= book.get("total_pages"):
            book["status"] = "complete"
        self._save()
        return True

    def set_pages_read(self, title: str, pages: int) -> bool:
        """Add `pages` to current pages-read. Do not accept negative values.
        If total_pages known, cap total read at total_pages.
        Appends a log entry for today with the actual added pages (may be less than requested if capped).
        """
        try:
            pages = int(pages)
        except Exception:
            return False
        if pages < 0:
            return False
        book = self.find_book(title)
        if not book:
            return False
        current = self.get_pages_read(book)
        tp = book.get("total_pages")
        if tp is not None:
            remaining = max(0, tp - current)
            to_add = min(pages, remaining)
        else:
            to_add = pages
        if to_add <= 0:
            # nothing to add
            return True
        # append a log for today
        book.setdefault("logs", []).append({"date": date.today().isoformat(), "pages": int(to_add)})
        # update status
        if tp is not None and self.get_pages_read(book) >= tp:
            book["status"] = "complete"
        else:
            book["status"] = "reading"
        self._save()
        return True

    def remove_book(self, title: str) -> bool:
        book = self.find_book(title)
        if not book:
            return False
        self._data["books"].remove(book)
        self._save()
        return True

    def set_status(self, title: str, status: str) -> bool:
        book = self.find_book(title)
        if not book:
            return False
        # accept new category names: plan, reading, complete
        if status not in ("plan", "reading", "complete"):
            return False
        book["status"] = status
        self._save()
        return True

    def log_pages(self, title: str, pages: int, when: Optional[str] = None) -> bool:
        book = self.find_book(title)
        if not book:
            return False
        if when:
            try:
                datetime.fromisoformat(when)
                d = when
            except Exception:
                d = date.today().isoformat()
        else:
            d = date.today().isoformat()
        book["logs"].append({"date": d, "pages": pages})
        # if pages make it finished and total_pages known, set status
        if book.get("total_pages"):
            if self.get_pages_read(book) >= (book.get("total_pages") or 0):
                book["status"] = "complete"
            else:
                book["status"] = "reading"
        else:
            book["status"] = "reading"
        self._save()
        return True

    def get_pages_read(self, book: Dict) -> int:
        return sum(int(l.get("pages", 0)) for l in book.get("logs", []))

    def progress(self, title: str) -> Optional[Dict]:
        book = self.find_book(title)
        if not book:
            return None
        read = self.get_pages_read(book)
        total = book.get("total_pages")
        percent = None
        if total and total > 0:
            percent = round(read / total * 100, 2)
        return {"title": book["title"], "read": read, "total": total, "percent": percent, "status": book.get("status")}

    def pages_read_today(self) -> Dict[str, int]:
        today = date.today().isoformat()
        res = {}
        for b in self._data["books"]:
            s = sum(l.get("pages", 0) for l in b.get("logs", []) if l.get("date") == today)
            if s:
                res[b["title"]] = s
        return res
    def total_stats(self) -> Dict:
        """Return total pages read per book and overall total.

        Returns a dict: {"books": {title: pages, ...}, "total": total_pages}
        Only books with any pages read are included in the `books` mapping.
        """
        per_book = {}
        total = 0
        for b in self._data.get("books", []):
            s = sum(int(l.get("pages", 0)) for l in b.get("logs", []))
            if s:
                per_book[b["title"]] = s
                total += s
        return {"books": per_book, "total": total}

    def monthly_stats(self, year: int, month: int) -> Dict[int, Dict]:
        """Return detailed monthly stats.

        Returns mapping day -> {"total": total_pages_on_day, "books": {title: pages_on_day, ...}}
        Only books with >0 pages on that day are included in the day's `books` mapping.
        """
        res: Dict[int, Dict] = {}
        for b in self._data.get("books", []):
            for l in b.get("logs", []):
                try:
                    d = datetime.fromisoformat(l["date"]) if isinstance(l["date"], str) else l["date"]
                except Exception:
                    continue
                if d.year == year and d.month == month:
                    day = d.day
                    pages = int(l.get("pages", 0))
                    if day not in res:
                        res[day] = {"total": 0, "books": {}}
                    res[day]["total"] += pages
                    res[day]["books"][b["title"]] = res[day]["books"].get(b["title"], 0) + pages
        return res
