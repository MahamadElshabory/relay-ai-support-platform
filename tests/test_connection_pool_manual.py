
from app.db.session import engine


def main():
    connections = []

    try:
        for i in range(6):
            conn = engine.connect()
            connections.append(conn)

            print(f"\nConnection {i + 1} opened")
            print(engine.pool.status())

        print("\nAll 6 connections are checked out.")

    finally:
        for conn in connections:
            conn.close()

        print("\nAll connections returned to pool.")
        print(engine.pool.status())


if __name__ == "__main__":
    main()
