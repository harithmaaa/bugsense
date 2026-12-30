"""Give an existing account admin rights.  Run it on the server, in the backend folder:

    python make_admin.py you@example.com            (make admin)
    python make_admin.py you@example.com --remove   (take admin away)

For a MySQL site, set DATABASE_URL first (PowerShell: $env:DATABASE_URL="mysql://...").
There is deliberately no way to do this from the website.
"""

import os
import sys

import database

# Same database the website uses: DATABASE_URL if it is set (MySQL), otherwise the SQLite file.
DB = os.environ.get("DATABASE_URL") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "bugsense.db")


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if len(args) != 1:
        print(__doc__)
        return 1
    database.init_db(DB)
    remove = "--remove" in sys.argv
    if not database.set_admin(DB, args[0], not remove):
        print(f"No account with the email {args[0]}. Register it on the website first.")
        return 1
    print(f"{args[0]} is {'no longer' if remove else 'now'} an admin.")
    return 0


if __name__ == "__main__":
    sys.exit(main())