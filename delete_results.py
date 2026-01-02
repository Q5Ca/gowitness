#!/usr/bin/env python3
import sqlite3
import sys

def delete_by_pattern(conn, pattern):
    """Delete results by URL pattern"""
    cur = conn.cursor()
    cur.execute("DELETE FROM results WHERE url LIKE ?", (f"%{pattern}%",))
    return cur.rowcount

def delete_by_status(conn, status_code):
    """Delete results by HTTP status code"""
    cur = conn.cursor()
    cur.execute("DELETE FROM results WHERE response_code = ?", (status_code,))
    return cur.rowcount

def delete_failed(conn):
    """Delete all failed scans"""
    cur = conn.cursor()
    cur.execute("DELETE FROM results WHERE failed = 1")
    return cur.rowcount

def delete_by_domain(conn, domain):
    """Delete all results from a specific domain"""
    cur = conn.cursor()
    cur.execute("DELETE FROM results WHERE url LIKE ?", (f"%://{domain}%",))
    return cur.rowcount

def delete_all(conn):
    """Delete ALL results (careful!)"""
    cur = conn.cursor()
    cur.execute("DELETE FROM results")
    return cur.rowcount

def list_stats(conn):
    """Show current statistics"""
    cur = conn.cursor()
    
    total = cur.execute("SELECT COUNT(*) FROM results").fetchone()[0]
    failed = cur.execute("SELECT COUNT(*) FROM results WHERE failed = 1").fetchone()[0]
    
    print(f"\n=== Database Statistics ===")
    print(f"Total results: {total}")
    print(f"Failed scans: {failed}")
    print(f"Successful scans: {total - failed}")
    
    # Top status codes
    print("\nTop HTTP status codes:")
    for code, count in cur.execute(
        "SELECT response_code, COUNT(*) as cnt FROM results GROUP BY response_code ORDER BY cnt DESC LIMIT 5"
    ).fetchall():
        print(f"  {code}: {count}")

def main():
    db_path = 'gowitness.sqlite3'
    conn = sqlite3.connect(db_path)
    
    if len(sys.argv) < 2:
        print("Usage:")
        print("  python3 delete_results.py stats")
        print("  python3 delete_results.py pattern <pattern>")
        print("  python3 delete_results.py status <code>")
        print("  python3 delete_results.py failed")
        print("  python3 delete_results.py domain <domain>")
        print("  python3 delete_results.py all")
        list_stats(conn)
        sys.exit(1)
    
    command = sys.argv[1]
    
    if command == "stats":
        list_stats(conn)
    elif command == "pattern" and len(sys.argv) > 2:
        pattern = sys.argv[2]
        count = delete_by_pattern(conn, pattern)
        print(f"Deleted {count} results matching '{pattern}'")
        conn.commit()
    elif command == "status" and len(sys.argv) > 2:
        status = int(sys.argv[2])
        count = delete_by_status(conn, status)
        print(f"Deleted {count} results with status {status}")
        conn.commit()
    elif command == "failed":
        count = delete_failed(conn)
        print(f"Deleted {count} failed results")
        conn.commit()
    elif command == "domain" and len(sys.argv) > 2:
        domain = sys.argv[2]
        count = delete_by_domain(conn, domain)
        print(f"Deleted {count} results from {domain}")
        conn.commit()
    elif command == "all":
        confirm = input("Delete ALL results? Type 'yes' to confirm: ")
        if confirm == "yes":
            count = delete_all(conn)
            print(f"Deleted {count} results")
            conn.commit()
        else:
            print("Cancelled")
    else:
        print(f"Unknown command: {command}")
    
    conn.close()

if __name__ == "__main__":
    main()
