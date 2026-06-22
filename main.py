from diary import Diary
from datetime import datetime
import os
import sys


def read_int(prompt, minv=None, maxv=None):
    while True:
        try:
            s = input(prompt).strip()
            if s == "":
                return None
            v = int(s)
            if (minv is not None and v < minv) or (maxv is not None and v > maxv):
                print("Number out of allowed range.")
                continue
            return v
        except ValueError:
            print("Please enter a valid integer.")


def clear_screen():
    if os.name == 'nt':
        os.system('cls')
    else:
        os.system('clear')


def select_menu(title: str, options):
    """Simple cross-platform arrow-key menu. Return index of selected option."""
    # try Windows msvcrt
    selected = 0
    while True:
        clear_screen()
        print(f"== {title} ==\n")
        for i, opt in enumerate(options):
            prefix = '>' if i == selected else ' '
            print(f"{prefix} {opt}")
        print("\nUse Up/Down arrows to navigate, Enter to select, or type number.")
        # read single key
        try:
            if os.name == 'nt':
                import msvcrt
                ch = msvcrt.getch()
                if ch in (b'\r', b'\n'):
                    return selected
                if ch == b'0':
                    # allow number keys but simple: read full line
                    pass
                if ch == b'q':
                    return None
                if ch in (b'\xe0', b'\x00'):
                    ch2 = msvcrt.getch()
                    if ch2 == b'H':  # up
                        selected = (selected - 1) % len(options)
                    elif ch2 == b'P':  # down
                        selected = (selected + 1) % len(options)
                else:
                    # try numeric selection
                    try:
                        n = int(ch.decode(errors='ignore'))
                        if 1 <= n <= len(options):
                            return n - 1
                    except Exception:
                        pass
            else:
                # posix: read line or single escape sequences
                import termios, tty
                fd = sys.stdin.fileno()
                old = termios.tcgetattr(fd)
                try:
                    tty.setraw(fd)
                    ch = sys.stdin.read(1)
                    if ch == '\r' or ch == '\n':
                        return selected
                    if ch == '\x1b':
                        seq = sys.stdin.read(2)
                        if seq == '[A':
                            selected = (selected - 1) % len(options)
                        elif seq == '[B':
                            selected = (selected + 1) % len(options)
                    else:
                        try:
                            n = int(ch)
                            if 1 <= n <= len(options):
                                return n - 1
                        except Exception:
                            pass
                finally:
                    termios.tcsetattr(fd, termios.TCSADRAIN, old)
        except Exception:
            # fallback to text input
            s = input("Choose option number: ").strip()
            try:
                i = int(s) - 1
                if 0 <= i < len(options):
                    return i
            except Exception:
                print("Invalid choice.")


def main():
    d = Diary()
    # filter modes
    filter_modes = [
        ("alpha_asc", "Alphabet A→Z"),
        ("alpha_desc", "Alphabet Z→A"),
        ("pages_asc", "Pages ↑"),
        ("pages_desc", "Pages ↓"),
        ("status_asc", "Status plan→complete"),
        ("status_desc", "Status complete→plan"),
    ]
    cur_filter = 0

    def sort_books(books, mode):
        order = {"plan": 0, "reading": 1, "complete": 2}
        if mode == "alpha_asc":
            return sorted(books, key=lambda b: b["title"].lower())
        if mode == "alpha_desc":
            return sorted(books, key=lambda b: b["title"].lower(), reverse=True)
        if mode == "pages_asc":
            def pkey(b):
                tp = b.get("total_pages")
                return tp if tp is not None else float("inf")
            return sorted(books, key=pkey)
        if mode == "pages_desc":
            def pkey2(b):
                tp = b.get("total_pages")
                return -(tp if tp is not None else -1)
            return sorted(books, key=pkey2)
        if mode == "status_asc":
            return sorted(books, key=lambda b: order.get(b.get("status"), 99))
        if mode == "status_desc":
            return sorted(books, key=lambda b: order.get(b.get("status"), 99), reverse=True)
        return books

    while True:
        books = d.list_books()
        options = [
            "Add book",
            "Monthly stats",
            "Total stats",
            f"Filter: {filter_modes[cur_filter][1]}",
            "Exit",
            "",  # separator between menu and book list
        ]
        # append books (sorted)
        sorted_books = sort_books(books, filter_modes[cur_filter][0])
        for b in sorted_books:
            rating = b.get("rating")
            rating_str = str(rating) if rating is not None else "-"
            read = d.get_pages_read(b)
            totalp = b.get("total_pages")
            pages_str = f"{read}/{totalp}" if totalp is not None else f"{read}/?"
            options.append(f"{b['title']} | {pages_str} pages | {b.get('status')} | {rating_str}")

        sel = select_menu("Reading Diary", options)
        if sel is None:
            break
        # map selection
        if sel == 0:  # Add book
            title = input("Book title: ").strip()
            if not title:
                print("Title cannot be empty.")
                input("Press Enter to continue...")
                continue
            total = read_int("Total pages (Enter if unknown): ")
            added = d.add_book(title, total)
            print("Book added." if added else "Book already exists.")
            input("Press Enter to continue...")
            continue
        if sel == 1:  # Monthly stats
            try:
                s = input("Enter year-month (YYYY-MM, e.g. 2026-06): ").strip()
                y, m = map(int, s.split("-"))
            except Exception:
                print("Invalid format.")
                input("Press Enter to continue...")
                continue
            stats = d.monthly_stats(y, m)
            if not stats:
                print("No records for that month.")
                input("Press Enter to continue...")
                continue
            month_total = sum(info.get("total", 0) for info in stats.values())
            print(f"Total pages read in {y}-{m:02d}: {month_total}")
            for day in sorted(stats.keys()):
                info = stats[day]
                print(f"Day {day}: {info.get('total',0)}")
                # per-book breakdown for the day
                for bt, pages in sorted(info.get("books", {}).items(), key=lambda x: x[0].lower()):
                    print(f"  {bt}: {pages}")
            input("Press Enter to continue...")
            continue
        if sel == 2:  # Total stats
            totals = d.total_stats()
            books_map = totals.get("books", {})
            overall = totals.get("total", 0)
            if not books_map:
                print("No pages read yet.")
                input("Press Enter to continue...")
                continue
            print("Pages read per book:")
            for bt, pages in sorted(books_map.items(), key=lambda x: x[0].lower()):
                print(f"  {bt}: {pages}")
            print(f"Total pages read across all books: {overall}")
            input("Press Enter to continue...")
            continue
        if sel == 3:  # Filter toggle
            cur_filter = (cur_filter + 1) % len(filter_modes)
            continue
        if sel == 4:  # Exit
            print("Goodbye!")
            break
        if sel == 5:  # separator
            continue

        # Book selected: index -> book
        book_index = sel - 6
        if 0 <= book_index < len(sorted_books):
            book = sorted_books[book_index]
            # book actions
            while True:
                act = select_menu(book["title"], ["Edit book info", "Delete book", "Back"])
                if act is None or act == 2:
                    break
                if act == 1:  # Delete
                    confirm = input(f"Are you sure you want to delete '{book['title']}'? (y/N): ").strip().lower()
                    if confirm == 'y':
                        ok = d.remove_book(book["title"])
                        print("Deleted." if ok else "Book not found.")
                    else:
                        print("Deletion cancelled.")
                    input("Press Enter to continue...")
                    break
                if act == 0:  # Edit
                    eact = select_menu("Edit", ["Change status", "Change title", "Change rating", "Change total pages", "Add pages read", "Back"])
                    if eact is None or eact == 5:
                        continue
                    if eact == 0:  # Change status
                        status = input("New status (plan/reading/complete): ").strip()
                        if status not in ("plan", "reading", "complete"):
                            print("Invalid status.")
                            input("Press Enter to continue...")
                            continue
                        ok = d.set_status(book["title"], status)
                        if ok and status == "complete":
                            rating = read_int("Enter rating 0-10: ", minv=0, maxv=10)
                            if rating is not None:
                                d.set_rating(book["title"], rating)
                        print("Updated." if ok else "Book not found.")
                        input("Press Enter to continue...")
                    elif eact == 1:  # Change title
                        newt = input("New title: ").strip()
                        if not newt:
                            print("Title cannot be empty.")
                            input("Press Enter to continue...")
                            continue
                        ok = d.edit_title(book["title"], newt)
                        print("Title updated." if ok else "Failed to update title (duplicate?).")
                        input("Press Enter to continue...")
                        break
                    elif eact == 2:  # Change rating
                        rating = read_int("Enter rating 0-10 (empty to clear): ", minv=0, maxv=10)
                        if rating is None:
                            d.set_rating(book["title"], None)
                            print("Rating cleared.")
                        else:
                            d.set_rating(book["title"], rating)
                            print("Rating set.")
                        input("Press Enter to continue...")
                    elif eact == 3:  # Change total pages
                        tp = read_int("Enter total pages (empty to clear): ")
                        ok = d.set_total_pages(book["title"], tp)
                        if not ok:
                            # determine if failure was because tp < already read
                            refreshed = d.find_book(book["title"])
                            current_read = d.get_pages_read(refreshed) if refreshed else 0
                            if tp is not None and tp < current_read:
                                print(f"Action not performed: total pages ({tp}) is less than pages already read ({current_read}).")
                            else:
                                print("Failed to update total pages.")
                        else:
                            if tp is None:
                                print("Total pages cleared.")
                            else:
                                print("Total pages updated.")
                        input("Press Enter to continue...")
                    elif eact == 4:  # Add pages read
                        pr = read_int("Enter pages to add (integer, >=0): ", minv=0)
                        if pr is None:
                            print("No value entered.")
                            input("Press Enter to continue...")
                            continue
                        ok = d.set_pages_read(book["title"], pr)
                        if not ok:
                            print("Failed to add pages (invalid input or book not found).")
                        else:
                            print("Pages added.")
                        input("Press Enter to continue...")
                    # reload book reference after edits
                    books = d.list_books()
                    sorted_books = sort_books(books, filter_modes[cur_filter][0])
                    # find possibly renamed book
                    break
        else:
            print("Invalid selection.")
            input("Press Enter to continue...")


if __name__ == '__main__':
    main()
