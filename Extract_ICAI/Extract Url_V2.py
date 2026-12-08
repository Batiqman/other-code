import os
import re
from urllib.parse import urljoin

import requests
import wget
from bs4 import BeautifulSoup


def create_folder(folder_name):
    if not os.path.exists(folder_name):
        os.makedirs(folder_name)


def download_pdf(link, content):
    try:
        # Download the file
        filename = wget.download(link)
        # Extract the extension from the original filename
        original_extension = os.path.splitext(filename)[1]
        # Sanitize the content name
        content = sanitize_filename(content)
        # Rename the downloaded file with the specified content name and original extension
        os.rename(filename, f"{content}{original_extension}")
        print(f"File '{content}{original_extension}' downloaded successfully.")
    except Exception as e:
        print(f"Error downloading file: {e}")


def sanitize_filename(filename):
    # Characters not allowed in Windows filenames
    illegal_chars = r'[<>:"/\\|?*]'

    # Replace illegal characters with an underscore
    sanitized_filename = re.sub(illegal_chars, '', filename)

    return sanitized_filename


def write_to_file(links, filename):
    # Create a set to store existing lines
    existing_lines = set()

    # Read existing lines if file exists
    try:
        with open(filename, 'r') as file:
            for line in file:
                existing_lines.add(line.strip())
    except FileNotFoundError:
        pass

    # Open the file in append mode
    with open(filename, 'a') as file:
        for link in links:
            # Construct the line to write
            line = f"{link['content']:<60}::{link['href']}\n"

            # Check if the line is already written
            if line.strip() not in existing_lines:
                # Write the line if it's not a duplicate
                file.write(line)
                existing_lines.add(line.strip())


def extract_path(file_path, urls):
    pattern = r'(.*?)\s*::(.*)'
    with open(file_path, 'r') as file:
        for line in file:
            file_content = line.strip()
            matches = re.findall(pattern, file_content)
            for match in matches:
                content = match[0].strip()
                url = match[1].strip()
                # Check if URL is a file path
                if os.path.isfile(url):
                    content = sanitize_filename(content)
                    print(f"Attempting to change to directory: {content}")
                    os.chdir(content)
                    print(f"Current directory after changing: {os.getcwd()}")
                    print(f"Attempting to extract path for file: {url}")
                    extract_path(url, urls)
                else:
                    # Check if URL starts with 'http'
                    if url.endswith(('.pdf', '.rar')):
                        download_pdf(url, content)
                    else:
                        if not url.startswith('http'):
                            url = urljoin(urls, url)
                        content = sanitize_filename(content)
                        create_folder(content)
                        print(f"Attempting to change to directory: {content}")
                        os.chdir(content)
                        print(f"Current directory after changing: {os.getcwd()}")
                        print(f"Attempting to extract path for file: {url}")
                        extract_href(url)
                        extract_path('URL.txt', url)
                        print(f"Directory after file extraction complete: {os.getcwd()}")
                        print(f"Current directory after changing: {os.getcwd()}")

        os.chdir('..')
        print(f"Current directory after changing: {os.getcwd()}")


def extract_ultag(ul_tags):
    links = []
    links_folder = []

    for li in ul_tags.find_all('li', recursive=False):
        nested_ul = li.find('ul')
        if nested_ul:
            for elem in li.contents:
                if elem.name == 'ul':
                    break
                if isinstance(elem.string, str):
                    stripped_text = elem.string.strip()
                    if stripped_text:
                        file = sanitize_filename(stripped_text)
                        print(f"Attempting to change to directory: {file}")
                        href = elem.get('href')
                        if href:
                            download_pdf(href,file)
                        create_folder(file)
                        os.chdir(file)
                        print(f"Current directory after changing: {os.getcwd()}")
                        file_path = os.path.join(os.getcwd(), 'URL.txt')
                        links_folder.append({'href': file_path, 'content': stripped_text})
            links.extend(extract_ultag(nested_ul))  # Recursively extract links from nested ul
            os.chdir('..')
            print(f"Current directory after changing: {os.getcwd()}")
            write_to_file(links_folder, 'URL.txt')
        else:
            # If no nested ul, extract links from li with href
            link = li.find('a')
            if link and link.get('href'):
                href = link.get('href')
                content = link.text.strip()
                links.append({'href': href, 'content': content})
                write_to_file(links, 'URL.txt')
    return links_folder


def extract_href(url):
    try:
        response = requests.get(url)
        if response.status_code == 200:
            soup = BeautifulSoup(response.content, 'html.parser')
            links = []
            selectors = ['.table-responsive', '.col-lg-3.col-6.col-md-4',
                         '.col-md-8.offset-md-2', '.col-lg-2.col-md-6']
            for selector in selectors:
                elements = soup.select(selector)
                if elements:
                    for element in elements:
                        if 'cart-table' in element.attrs.get('class', []):
                            for tr_tag in element.find_all('tr'):
                                td_tags = tr_tag.find_all('td')
                                if len(td_tags) >= 2:
                                    content = td_tags[-2].get_text(strip=True)
                                    a_tag = td_tags[-1].find('a', href=True)
                                    if a_tag:
                                        href = a_tag['href']
                                        links.append({'content': content, 'href': href})
                        elif element.find('ul'):
                            ul_tags = element.select('ul:not(ul *)')
                            for ul_tag in ul_tags:
                                links += extract_ultag(ul_tag)
                        else:
                            header = ''
                            for tr_tag in element.find_all('tr'):
                                td_tags = tr_tag.find_all('td')
                                for td_tag in td_tags:
                                    if td_tag.get('align') == 'center':
                                        strong_tag = td_tag.select_one('strong')
                                        for span in strong_tag.find_all('span'):
                                            span.decompose()
                                        header = strong_tag.get_text(strip=False)
                                        if header:
                                            header = header
                                if tr_tag.find_parent('tbody'):
                                    if len(td_tags) >= 2:
                                        content = td_tags[-2].get_text(strip=True)
                                        a_tag = td_tags[-1].find('a', href=True)
                                        if a_tag:
                                            href = a_tag['href']
                                            links.append({'content': header+content, 'href': href})
                                else:
                                    for a_tag in element.find_all('a', href=True):
                                        content = a_tag.get_text(strip=True)
                                        if content:
                                            href = a_tag['href']
                                            links.append({'content': content, 'href': href})
            write_to_file(links, 'URL.txt')
            return links
    except requests.exceptions.RequestException as e:
        print(f"Failed to fetch URL: {url}. Error: {e}")
        return None
    except Exception as e:
        print(f"An error occurred: {e}")
        return None


def process_links(urls):
    extract_href(urls)
    extract_path('URL.txt', urls)


if __name__ == "__main__":
    URL = input('URL:')
    process_links(URL)
