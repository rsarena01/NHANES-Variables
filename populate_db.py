import sqlite3

con = sqlite3.connect('NHANES_Variable_DB')
cur = con.cursor()


lookup_tables = """
INSERT OR IGNORE INTO variables (variable_code)
SELECT DISTINCT variable
FROM staged;

INSERT OR IGNORE into files (file_name)
SELECT DISTINCT file_name
FROM staged;

INSERT OR IGNORE INTO cycles (cycle_label, begin_year, end_year)
SELECT DISTINCT cycle_label, begin_year, end_year
FROM staged;

INSERT OR IGNORE INTO components (component_name)
SELECT DISTINCT component 
FROM staged;
"""

file_instances = """
INSERT OR IGNORE INTO file_instances (
file_id, component_id, cycle_id, data_url
)
SELECT DISTINCT f.file_id, c.component_id, cy.cycle_id, s.data_url
FROM staged s
JOIN files f
ON f.file_name = s.file_name
JOIN components c 
ON c.component_name = s.component
JOIN cycles cy
ON cy.cycle_label = s.cycle_label;
"""
variable_file_instances = """
INSERT OR IGNORE INTO variable_file_instances(
variable_id, file_instance_id, variable_description
)
SELECT DISTINCT v.variable_id, fi.file_instance_id, s.var_desc
FROM staged s
JOIN variables v 
ON s.variable = v.variable_code
JOIN files f
ON f.file_name = s.file_name
JOIN components c 
ON c.component_name = s.component
JOIN cycles cy
ON cy.cycle_label = s.cycle_label
JOIN file_instances fi
ON f.file_id = fi.file_id
AND fi.component_id = c.component_id
AND fi.cycle_id = cy.cycle_id;
"""
create_indicies = """
DROP INDEX IF EXISTS variable_code_idx;
DROP INDEX IF EXISTS variable_id_idx;
DROP INDEX IF EXISTS file_instance_id_idx;

CREATE INDEX variable_code_idx ON variables(variable_code); 

CREATE INDEX variable_id_idx ON variable_file_instances(variable_id);

CREATE INDEX file_instance_id_idx ON variable_file_instances(file_instance_id);
"""
search_table = """
DROP TABLE IF EXISTS search_variables;

CREATE VIRTUAL TABLE search_variables
USING FTS5 (variable_code, variable_description);

INSERT INTO search_variables(variable_code, variable_description)
SELECT v.variable_code, vfi.variable_description
FROM variables v
JOIN variable_file_instances vfi
ON v.variable_id = vfi.variable_id;
"""

cur.executescript(lookup_tables)
cur.executescript(file_instances)
cur.executescript(variable_file_instances)
cur.executescript(create_indicies)
cur.executescript(search_table)
con.commit()
con.close()

