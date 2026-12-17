
import database as db

usernames = ["admin2", "admin3", "admin4"]

with db.get_db() as conn:
    for username in usernames:
        result = conn.execute(
            "DELETE FROM users WHERE username = ? AND role = 'admin'",
            (username,)
        )
        if result.rowcount:
            print(f"Deleted: {username}")
        else:
            print(f"Not found or not an admin: {username}")

print("Finished.")
