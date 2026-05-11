import threading
from concurrent.futures import ThreadPoolExecutor, ProcessPoolExecutor
import requests
import pandas as pd
import warnings
from bs4 import BeautifulSoup
import re
import time
from diskcache import Cache
from urllib.parse import urljoin, urlparse

# globals 
file_cache = Cache('./filecache')
html_cache = Cache('./htmlcache')

thread_local = threading.local()

valid_years = [1999, 2001, 2003, 2005, 2007, 2009, 2011, 2013, 2015, 2017, 2021]
components = ['Dietary', 'Examination', 'Laboratory', 'Questionnaire']

pattern = re.compile(r'^[A-Za-z0-9_,()/]+-[A-Za-z0-9_,()/]+$')

def build_params(component, begin_year):
    """Uses NHANES survey components and survey years to construct URL parameters"""
    if component not in components:
        raise ValueError('Invalid component')
    if begin_year not in valid_years:
        raise ValueError('Invalid year')
    
    if begin_year == 2017:
        params = f'?Component={component}&Cycle={begin_year}-2020'
        
    elif begin_year == 2021:
        params = f'?Component={component}&Cycle={begin_year}-2023'
        
    else:
        params = f'?Component={component}&CycleBeginYear={begin_year}'
    
    return params

    
def get_session():
    if not hasattr(thread_local, 'session'):
        thread_local.session = requests.Session()
    return thread_local.session
    

def get_page(doc_url):
    # reuse existing session
    r = get_session().get(doc_url, timeout=15)
    if not r.ok:
        raise ConnectionError(f"Failed to retrieve {doc_url} (status {r.status_code})")
    return r.text

    
def parse_file_list(html):
    base = 'https://wwwn.cdc.gov'
    soup = BeautifulSoup(html, 'lxml')
    storage_dict = {
        'desc':[],
        'data_file':[],
        'doc_file':[]
    }
    
    for row in soup.find_all('tr'):
        desc_cell = row.find('td', class_='text-left')
        if not desc_cell:
            continue
        desc = desc_cell.get_text(strip=True)
        
        links = row.find_all('a')
        if len(links) < 2:
            continue
        doc_file = urljoin(base, links[0].get('href'))
        data_file = urljoin(base, links[1].get('href'))

        doc_path = urlparse(doc_file).path.lower()
        data_path = urlparse(data_file).path.lower()

        if not doc_path.endswith('.htm'):
            continue

        if not data_path.endswith('.xpt'):
            continue
        
        storage_dict['desc'].append(desc)
        storage_dict['data_file'].append(data_file)
        storage_dict['doc_file'].append(doc_file)
            
    return pd.DataFrame(storage_dict).dropna(subset=['doc_file'])
    

def get_files(component, begin_year):
    """returns a dataframe of the Data File Name, Doc File, and Data File for a NHANES
    survey component and survey year"""

    # construct URL
    base = f'https://wwwn.cdc.gov/nchs/nhanes/search/datapage.aspx'
    
    params = build_params(component, begin_year)
    html = get_page(base+params)
    
    return parse_file_list(html)
    

def get_cached_files(component, year):
    key = f'{component}_{year}'
    cached = file_cache.get(key)
    # check if cached
    if cached is not None:
        return cached
    # if not cached, store
    df = get_files(component, year)
    file_cache.set(key, df)

    return df 

def build_tasks(component, year):
    tasks = []
    df = get_cached_files(component, year)
    for _, row in df.iterrows():
        tasks.append({'doc_url':row['doc_file'], 'data_url':row['data_file'],'file_name':row['desc'], 'component':component, 'year':year})

    return tasks 

    
def get_html(task):
    doc_url = task['doc_url']
    data_url = task['data_url']
    fname = task['file_name']
    component = task['component']
    year = task['year']
    
    if not doc_url.lower().endswith('.htm'):
        warnings.warn(f'Invalid file type: {doc_url}.')
        return {'doc_url':doc_url, 'data_url':data_url, 'description': fname, 'status':'invalid', 'component':component, 'year':year, 'html':None}

    # cache key
    cache_key = doc_url
    # hashed html
    cached = html_cache.get(cache_key)
    if cached is not None:
        return {'doc_url':doc_url, 'data_url':data_url, 'description': fname, 'status':'cached', 'component':component, 'year':year, 'html':cached}
    try:
        # shared session per thread
        r = get_session().get(doc_url, timeout=15)
        r.raise_for_status()
        # store html in cache
        html_cache.set(cache_key,r.text)
        return {'doc_url':doc_url, 'data_url':data_url, 'description': fname, 'status':'ok', 'component':component, 'year':year, 'html':r.text}

    except requests.exceptions.Timeout:
        return {'doc_url': doc_url, 'data_url':data_url, 'description':fname, 'status':'timeout', 'component':component, 'year':year, 'html':None}
    except requests.HTTPError as e:
        return {'doc_url':doc_url, 'data_url':data_url, 'description':fname, 'status':'error', 'component':component, 'year':year, 'html':None, 'error':str(e)}
    except requests.RequestException as e:
        return {'doc_url':doc_url, 'data_url':data_url, 'description':fname, 'status':'error', 'component':component, 'year':year, 'html':None, 'error':str(e)}
    except Exception as e:
        return {'doc_url':doc_url, 'data_url':data_url, 'description':fname, 'status':'error', 'component':component, 'year':year, 'html':None, 'error':str(e)}

def fetch_with_retries(task, max_attempts=3, sleep_time=15):
    for attempt in range(max_attempts):
        result = get_html(task)
        
        if result['status'] in ('ok', 'cached'):
            return result

        elif result['status'] == 'timeout':
            time.sleep(sleep_time)

        else:
            # non-retryable error
            return result
    
    # exhausted retries 
    result['status'] = 'failed'
    return result
    

def fetch_all_html(tasks, max_workers=20):
    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        results = list(executor.map(fetch_with_retries, tasks))

        return results

def split_results(results):
    success = []
    failed = []
    for r in results:
        if r.get('html'):
            success.append(r)
        else:
            failed.append(r)

    return success, failed


def prepare_parse_inputs(successful_results):
    return [(r['doc_url'], r['data_url'], r['description'], r['html'], r['component'], r['year']) for r in successful_results]


def parse_vars(args):
    doc_url, data_url, fname, html, component, year = args
    rows = []
    soup = BeautifulSoup(html, 'lxml')
    
    for h in soup.find_all('h3'):
        text = h.text.strip()
        if '-' not in text:
            continue
    
        text = text.replace(' ', '')
        if pattern.match(text):
            code, cname = text.split('-')
    
            if code != 'SEQN':
                rows.append({
                    'variable':code,
                    'data_url':data_url,
                    'var_desc':cname,
                    'file_name':fname,
                    'component':component,
                    'year':year
                })

    return rows 

def parse_all(parse_inputs, max_workers=8):
    with ProcessPoolExecutor(max_workers=max_workers) as executor:
        results = list(executor.map(parse_vars, parse_inputs))
    
    # flatten
    return [row for sublist in results for row in sublist]

def cycle_fields(year):
    if year == 2017:
        return '2017-2020', 2017, 2020
    if year == 2021:
        return '2021-2023', 2021, 2023
    else:
        return f'{year}-{year+2}', year, year+1






