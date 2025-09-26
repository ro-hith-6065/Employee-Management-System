
DROP TABLE IF EXISTS users;
CREATE TABLE users (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  name TEXT NOT NULL,
  email TEXT NOT NULL UNIQUE,
  password_hash TEXT NOT NULL,     
  password_salt TEXT NOT NULL,     
  role TEXT NOT NULL,              
  salary INTEGER NOT NULL,         
  is_manager INTEGER NOT NULL DEFAULT 0,
  created_at DATETIME DEFAULT CURRENT_TIMESTAMP
);

DROP TABLE IF EXISTS salary_history;
CREATE TABLE salary_history (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id INTEGER NOT NULL,
  change_amount INTEGER NOT NULL,   
  old_salary INTEGER NOT NULL,
  new_salary INTEGER NOT NULL,
  note TEXT,
  changed_by INTEGER,               
  changed_at DATETIME DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY(user_id) REFERENCES users(id),
  FOREIGN KEY(changed_by) REFERENCES users(id)
);