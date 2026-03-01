import json
import time
import types
from operator import indexOf
from typing import Optional

import psycopg
from selenium import webdriver
from selenium.webdriver.common.by import By


def dept_link_scraper(driver: webdriver.Chrome):
    """
    Get the links for all departments

    Parameters
    ----------
    driver : webdriver.Chrome
        Selenium driver

    Returns
    -------
    dict
        Dictionary containing all the department links
    """

    print("(1/4) Getting Links of Departments", end="\r")
    driver.get("https://www.nsut.ac.in/en/departments")
    items = driver.find_elements(
        By.CSS_SELECTOR, ".views-field.views-field-name [href]"
    )
    deptlinks = {}

    for item in items:
        deptlinks[item.text] = item.get_attribute("href")
    return deptlinks


def fac_links_scraper(driver: webdriver.Chrome, deptlinks: dict):
    """Get links for all the faculty pages in the departments

    Parameters
    ----------
    driver : webdriver.Chrome
        Selenium driver
    deptlinks : dict
        The department links dictionary

    Returns
    -------
    dict
        Dictionary containing all the faculty page links
    """
    print("(2/4) Getting Links of all faculty pages", end="\r")
    faclinks = {}
    for department in deptlinks.keys():
        print(
            f"(2/4) Getting Links of all faculty pages({indexOf(deptlinks, department)+1}/{len(deptlinks.keys())})",
            end="\r",
        )
        link = deptlinks[department]
        driver.get(link)
        item = (
            driver.find_element(
                By.CSS_SELECTOR,
                "#block-views-block-department-left-sidebar-menu-block-1 > div > div > div > div > div",
            )
            .find_element(By.PARTIAL_LINK_TEXT, "Faculty")
            .get_attribute("href")
        )
        faclinks[department] = item
        time.sleep(1)
    return faclinks


def prof_links_scraper(driver: webdriver.Chrome, faclinks: dict):
    """
    Get links of all professors

    Parameters
    ----------
    driver : webdriver.Chrome
        Selenium driver
    faclinks : dict
        The dictionary containing all the faculty page links

    Returns
    -------
    dict
        Dictionary containing all the professors links
    """
    print("(3/4) Getting Links of all professors", end="\r")
    profiles = {}
    for department in faclinks.keys():
        print(
            f"(3/4) Getting Links of all professors({indexOf(faclinks, department)+1}/{len(faclinks.keys())})",
            end="\r",
        )
        links = []
        driver.get(faclinks[department])
        try:
            table = driver.find_element(By.CSS_SELECTOR, "table.table")
            for row in table.find_elements(By.TAG_NAME, "tr"):
                links.append(
                    row.find_elements(By.TAG_NAME, "td")[-1]
                    .find_element(By.PARTIAL_LINK_TEXT, "profile")
                    .get_attribute("href")
                )
            profiles[department] = links
        except:
            profiles[department] = []
        time.sleep(1)
    return profiles


def prof_data_scraper(driver: webdriver.Chrome, profiles: dict, deptlinks: dict):
    """Get all Professors data and push to JSON File.

    Parameters
    ----------
    driver : webdriver.Chrome
        Selenium driver
    profiles : dict
        The profile links dict
    """

    def element_helper(func: types.FunctionType) -> Optional[str]:
        try:
            return func()
        except:
            return None

    def get_prof_data(
        driver: webdriver.Chrome, profile_link: str, id: int, department_id: int
    ):
        driver.get(profile_link)
        name = element_helper(
            lambda: driver.find_element(
                By.CSS_SELECTOR, ".field.field--name-field-name"
            ).text
        )

        img = element_helper(
            lambda: driver.find_element(
                By.CSS_SELECTOR, ".field.field--name-field-faculty-image"
            )
            .find_element(By.TAG_NAME, "img")
            .get_attribute("src")
        )

        designation = element_helper(
            lambda: driver.find_element(
                By.CSS_SELECTOR, ".field.field--name-field-designation"
            ).text
        )

        qualifications = element_helper(
            lambda: driver.find_element(
                By.CSS_SELECTOR, ".field.field--name-field-qualification"
            )
            .find_element(By.CLASS_NAME, "field__item")
            .text
        )

        email = element_helper(
            lambda: driver.find_element(
                By.CSS_SELECTOR, ".field.field--name-field-email"
            )
            .find_element(By.CLASS_NAME, "field__item")
            .text.replace("[at]", "@")
            .replace("[dot]", ".")
        )
        return {
            "id": str(id).zfill(3),
            "name": name,
            "department": department_id,
            "designation": designation,
            "qualifications": qualifications,
            "email": email,
            "img_link": img,
            "nsut_link": profile_link,
        }

    print("(4/4) Getting Data of all professors", end="\r")
    id = 1
    department_id = 1
    newdata = {}

    for department in profiles.keys():
        newdata[department] = {}
        newdata[department]["professors"] = []

        for profile_link in profiles[department]:
            print(
                f"(3/4) Getting Data of all professors({indexOf(profiles[department],profile_link )+1}/{len(profiles[department])})",
                end="\r",
            )
            profdata = get_prof_data(driver, profile_link, id, department_id)
            profdata["public_id"] = str(department_id).zfill(2) + str(id).zfill(3)
            newdata[department]["professors"].append(profdata)
            id += 1
        newdata[department]["id"] = str(department_id).zfill(2)
        newdata[department]["link"] = deptlinks[department]
        department_id += 1

    with open("finaltestdata.json", "w") as fp:
        json.dump(newdata, fp, indent=4)


def pushtodb(db_url: str):
    """
    Pushes the data to a new Database

    Parameters
    ----------
    dbname : str
        The database name
    user : str
        Username
    password : str
        Password of the user
    """
    with open("finaltestdata.json", "r") as fp:
        data = json.load(fp)

    proflist = []
    for d in data:
        proflist.extend(data[d]["professors"])

    query = "INSERT INTO departments VALUES (%s, %s, %s)"
    rows = [(int(data[d]["id"]), d, data[d]["link"]) for d in data]

    query2 = "INSERT INTO professors VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)"
    rows2 = [
        (
            int(d["id"]),
            d["public_id"],
            d["name"],
            d["department"],
            d["designation"],
            d["qualifications"],
            d["email"],
            d["img_link"],
            d["nsut_link"],
        )
        for d in proflist
    ]

    with psycopg.connect(db_url) as conn:
        with conn.cursor() as cur:
            cur.executemany(query, rows)
            time.sleep(2)
            cur.executemany(query2, rows2)


opts = webdriver.ChromeOptions()
opts.add_argument("--headless")

driver = webdriver.Chrome(options=opts)
driver.maximize_window()

deptlinks = dept_link_scraper(driver)
faclinks = fac_links_scraper(driver, deptlinks)
profiles = prof_links_scraper(driver, faclinks)

prof_data_scraper(driver, profiles, deptlinks)
print("Data Succesfully scraped!")

yn = input("Push To DB? (y/N): ")
if yn.strip().lower() == "y":
    db_url = input("Paste DB URL(postgresql://username:password@host:port/db_name): ")
    pushtodb(db_url)
    print("Data Pushed to DB")
