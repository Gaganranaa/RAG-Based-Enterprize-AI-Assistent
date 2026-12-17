
import database as db

username = "shaili"

with db.get_db() as conn:
    user = conn.execute(
        "SELECT id, username, role FROM users WHERE username = ?",
        (username,)
    ).fetchone()

    if user:
        if user["role"] == "admin":
            print("This is an admin account. Not deleted.")
        else:
            conn.execute(
                "DELETE FROM users WHERE id = ?",
                (user["id"],)
            )
            print(f"User '{username}' deleted successfully.")
    else:
        print(f"User '{username}' not found.")
