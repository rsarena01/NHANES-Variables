import sqlite3 

def trace_callback(stmt):
    print(f'SQL: {stmy}')
          
con = sqlite3.connect('NHANES_Variable_DB')
con.set_trace_callback(trace_callback)
cur = con.cursor()

schema = """ 
DROP TABLE IF EXISTS staged;
DROP TABLE IF EXISTS variable_file_instances;
DROP INDEX IF EXISTS file_instance_id_idx;
DROP TABLE IF EXISTS variables;
DROP TABLE IF EXISTS files;
DROP TABLE IF EXISTS cycles;
DROP TABLE IF EXISTS components;
DROP TABLE IF EXISTS file_instances;

CREATE TABLE variables (
variable_id INTEGER PRIMARY KEY AUTOINCREMENT,
variable_code TEXT NOT NULL UNIQUE
);

CREATE TABLE files (
file_id INTEGER PRIMARY KEY AUTOINCREMENT,
file_name TEXT NOT NULL UNIQUE
);

CREATE TABLE cycles (
cycle_id INTEGER PRIMARY KEY AUTOINCREMENT,
cycle_label TEXT NOT NULL,
begin_year INTEGER NOT NULL UNIQUE,
end_year INTEGER NOT NULL UNIQUE
);

CREATE TABLE components (
component_id INTEGER PRIMARY KEY AUTOINCREMENT,
component_name TEXT NOT NULL UNIQUE
);

CREATE TABLE file_instances (
file_instance_id INTEGER PRIMARY KEY AUTOINCREMENT,
data_url TEXT NOT NULL,
file_id INT NOT NULL,
component_id INT NOT NULL,
cycle_id INT NOT NULL,
FOREIGN KEY (file_id) REFERENCES files(file_id),
FOREIGN KEY (component_id) REFERENCES components(component_id),
FOREIGN KEY (cycle_id) REFERENCES cycles(cycle_id),
UNIQUE(file_id, component_id, cycle_id)
);

CREATE TABLE variable_file_instances(
variable_instance_id INTEGER PRIMARY KEY AUTOINCREMENT,
variable_id INT NOT NULL,
file_instance_id INT NOT NULL,
variable_description TEXT NOT NULL,
FOREIGN KEY (variable_id) REFERENCES variables(variable_id),
FOREIGN KEY (file_instance_id) REFERENCES file_instances(file_instance_id),
UNIQUE(variable_id, file_instance_id)
);
""" 

cur.executescript(schema)
con.commit()
con.close()