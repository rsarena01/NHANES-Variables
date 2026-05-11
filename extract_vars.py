from utils import *
import sqlite3

con = sqlite3.connect('NHANES_Variable_DB')
cur = con.cursor()

if __name__ == '__main__':
    
    tasks = []
    for year in valid_years:
        for component in components:
            tasks.extend(build_tasks(component, year))

    results = fetch_all_html(tasks=tasks, max_workers=20)

    successful_results, _ = split_results(results)

    parse_inputs = prepare_parse_inputs(successful_results)

    rows = parse_all(parse_inputs, max_workers=8)

    df = pd.DataFrame(rows)
    df = df.apply(lambda col: col.str.strip() if col.dtype in ['object', 'string'] else col)

    out = df.copy()
    
    out[['cycle_label', 'begin_year', 'end_year']] = df['year'].apply(
    lambda x: pd.Series(cycle_fields(x)))

    out = out.drop(columns='year')

    out.to_sql('staged', con=con)

   
    


    
