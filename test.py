import os
from datetime import date
from diary import Diary


TEST_FILE = "test_diary_data.json"


def show(title: str, before, action_desc: str, result, after):
    print("----------------------------------------")
    print(f"STEP: {title}")
    print(f"Before: {before}")
    print(f"Action: {action_desc}")
    print(f"Result: {result}")
    print(f"After: {after}")


def run_tests():
    failures = []
    # ensure clean start
    if os.path.exists(TEST_FILE):
        os.remove(TEST_FILE)

    d = Diary(path=TEST_FILE)

    titles = [
        "Alpha",
        "beta",
        "Gamma-1?%№()",
        " delta ",
        "Echo_=",
        "FoO",
        "123start",
        "with space",
        "UPPERCASE",
        "mixedCASE!",
    ]

    totals = [100, 200, 150, None, 50, 20, 10, 999, 30, 5]

    # 1) Add 10 books
    for t, tp in zip(titles, totals):
        before = [b.get("title") for b in d.list_books()]
        ok = d.add_book(t, tp)
        after = [b.get("title") for b in d.list_books()]
        show(f"Add book '{t}'", before, f"add_book(title={t}, total={tp})", ok, after)
        if not ok:
            failures.append(f"Failed to add book {t}")

    # 2) find books
    for t in titles:
        b = d.find_book(t)
        show(f"Find '{t}'", None, f"find_book({t})", bool(b), b)
        if b is None:
            failures.append(f"Book not found after add: {t}")

    # 3) edit title (Alpha -> Alpha Edited)
    before = d.list_books()
    ok = d.edit_title("Alpha", "Alpha Edited")
    after = d.list_books()
    show("Edit title Alpha->Alpha Edited", [b.get("title") for b in before], "edit_title(Alpha, Alpha Edited)", ok, [b.get("title") for b in after])
    if not ok:
        failures.append("Failed to edit title Alpha")

    # 4) set total pages for a book that had None (delta)
    before = d.find_book(" delta ")
    ok = d.set_total_pages(" delta ", 42)
    after = d.find_book(" delta ")
    show("Set total pages for ' delta '", before, "set_total_pages(' delta ', 42)", ok, after)
    if not ok or after.get("total_pages") != 42:
        failures.append("Failed to set total pages for ' delta '")

    # 5) Add pages read normally
    before = d.get_pages_read(d.find_book("Alpha Edited"))
    ok = d.set_pages_read("Alpha Edited", 10)
    after = d.get_pages_read(d.find_book("Alpha Edited"))
    show("Add pages to Alpha Edited", before, "set_pages_read(Alpha Edited, 10)", ok, after)
    if not ok or after != before + 10:
        failures.append("Failed to add pages to Alpha Edited")

    # 6) Add pages again (should accumulate)
    before = d.get_pages_read(d.find_book("Alpha Edited"))
    ok = d.set_pages_read("Alpha Edited", 5)
    after = d.get_pages_read(d.find_book("Alpha Edited"))
    show("Add pages again to Alpha Edited", before, "set_pages_read(Alpha Edited, 5)", ok, after)
    if not ok or after != before + 5:
        failures.append("Failed to accumulate pages to Alpha Edited")

    # 7) Add pages beyond total -> should cap
    ok = d.set_total_pages("FoO", 20)
    before = d.get_pages_read(d.find_book("FoO"))
    d.set_pages_read("FoO", 15)
    mid = d.get_pages_read(d.find_book("FoO"))
    ok2 = d.set_pages_read("FoO", 100)
    after = d.get_pages_read(d.find_book("FoO"))
    show("Cap pages at total for FoO", before, "set_pages_read(FoO,15) then set_pages_read(FoO,100)", f"ok1={ok}, ok2={ok2}", after)
    if after != 20:
        failures.append("Capping pages at total failed for FoO")

    # 8) Negative pages should be rejected
    before = d.get_pages_read(d.find_book("FoO"))
    ok = d.set_pages_read("FoO", -5)
    after = d.get_pages_read(d.find_book("FoO"))
    show("Negative pages rejected for FoO", before, "set_pages_read(FoO,-5)", ok, after)
    if ok or after != before:
        failures.append("Negative pages incorrectly accepted for FoO")

    # 9) Invalid status should be rejected
    ok = d.set_status("FoO", "unknown_status")
    show("Invalid status rejected", None, "set_status(FoO,unknown_status)", ok, d.find_book("FoO").get("status"))
    if ok:
        failures.append("Invalid status was accepted")

    # 10) Set status complete and rating
    before = d.find_book("FoO").copy()
    ok = d.set_status("FoO", "complete")
    ok2 = d.set_rating("FoO", 9)
    after = d.find_book("FoO")
    show("Set complete and rating FoO", before, "set_status(FoO,complete); set_rating(FoO,9)", f"ok={ok}, ok2={ok2}", after)
    if after.get("rating") != 9:
        failures.append("Failed to set rating for FoO")

    # 11) Monthly stats should include today's logs
    y = date.today().year
    m = date.today().month
    # add more logs across days/months/years to validate monthly/yearly breakdowns
    # note: use explicit dates in ISO format
    d.log_pages("Alpha Edited", 2, when=f"{y}-{m:02d}-01")
    d.log_pages("Gamma-1?%№()", 4, when=f"{y}-{m:02d}-01")
    d.log_pages("with space", 7, when=f"{y}-{m:02d}-10")
    d.log_pages("beta", 3, when=f"{y}-05-15")
    d.log_pages("Alpha Edited", 5, when=f"{y-1}-12-31")

    stats = d.monthly_stats(y, m)
    # stats is mapping day -> {"total": int, "books": {title: pages}}
    total_logged = sum(info.get("total", 0) for info in stats.values())
    show("Monthly stats after extra logs", None, f"monthly_stats({y},{m})", stats, total_logged)
    if total_logged < 0:
        failures.append("Monthly stats total negative (unexpected)")

    # verify specific expected values for month/day/year
    # day 1 should have Alpha Edited:2 and Gamma:4
    day1 = stats.get(1, {})
    if day1.get("books", {}).get("Alpha Edited", 0) != 2 or day1.get("books", {}).get("Gamma-1?%№()", 0) != 4:
        failures.append("Monthly day-1 breakdown incorrect")
    # day 10 should have with space:7
    if stats.get(10, {}).get("books", {}).get("with space", 0) != 7:
        failures.append("Monthly day-10 breakdown incorrect")
    # year check: previous year Dec 31 for Alpha Edited
    prev_stats = d.monthly_stats(y-1, 12)
    if prev_stats.get(31, {}).get("books", {}).get("Alpha Edited", 0) != 5:
        failures.append("Yearly/monthly check for previous year failed")

    # total_stats check
    totals = d.total_stats()
    # compute expected per-book totals from logs we added + earlier daily logs
    expected_alpha = d.find_book("Alpha Edited") and d.get_pages_read(d.find_book("Alpha Edited"))
    if totals.get("books", {}).get("Alpha Edited", 0) != expected_alpha:
        failures.append("Total stats mismatch for Alpha Edited")

    # 12) Delete a book with confirmation simulated
    before = [b.get("title") for b in d.list_books()]
    ok = d.remove_book("123start")
    after = [b.get("title") for b in d.list_books()]
    show("Delete 123start", before, "remove_book(123start)", ok, after)
    if ok and "123start" in after:
        failures.append("Failed to delete 123start")

    print("")
    if failures:
        print("TESTS FAILED:\n" + "\n".join(failures))
        # cleanup on failure
        try:
            if os.path.exists(TEST_FILE):
                os.remove(TEST_FILE)
        except Exception:
            pass
        raise SystemExit(1)
    else:
        print("All tests passed.")

    # Interactive inspection for the user. Data will be deleted when user selects Exit.
    while True:
        print("\nInteractive view:\n1) Show total stats\n2) Show monthly stats (YYYY-MM)\n3) List books\n4) Exit and delete test data")
        choice = input("Choice: ").strip()
        if choice == '1':
            totals = d.total_stats()
            print("Pages per book:")
            for bt, pages in sorted(totals.get("books", {}).items(), key=lambda x: x[0].lower()):
                print(f"  {bt}: {pages}")
            print(f"Overall total: {totals.get('total',0)}")
        elif choice == '2':
            s = input("Enter year-month (YYYY-MM): ").strip()
            try:
                y, m = map(int, s.split("-"))
            except Exception:
                print("Invalid format")
                continue
            stats = d.monthly_stats(y, m)
            if not stats:
                print("No records for that month.")
            else:
                print(f"Total in {y}-{m:02d}: {sum(info.get('total',0) for info in stats.values())}")
                for day in sorted(stats.keys()):
                    info = stats[day]
                    print(f"Day {day}: {info.get('total',0)}")
                    for bt, pages in sorted(info.get('books', {}).items(), key=lambda x: x[0].lower()):
                        print(f"  {bt}: {pages}")
        elif choice == '3':
            for b in d.list_books():
                print(b)
        elif choice == '4' or choice.lower() == 'exit':
            try:
                if os.path.exists(TEST_FILE):
                    os.remove(TEST_FILE)
                    print("Test data deleted.")
            except Exception:
                pass
            break
        else:
            print("Unknown choice.")


if __name__ == '__main__':
    run_tests()
