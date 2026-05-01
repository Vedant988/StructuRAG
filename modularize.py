import os
import re

html_file = 'frontend/index.html'
with open(html_file, 'r', encoding='utf-8') as f:
    content = f.read()

# Extract styles
css_matches = re.findall(r'<style[^>]*>(.*?)</style>', content, re.DOTALL)
if css_matches:
    os.makedirs('frontend/css', exist_ok=True)
    with open('frontend/css/style.css', 'w', encoding='utf-8') as f:
        f.write('\n'.join(css_matches))
    # Replace in HTML
    content = re.sub(r'<style[^>]*>.*?</style>', '<link rel="stylesheet" href="/app/css/style.css" />', content, count=1, flags=re.DOTALL)
    # Remove remaining style tags
    content = re.sub(r'<style[^>]*>.*?</style>', '', content, flags=re.DOTALL)

# Extract scripts
js_matches = re.findall(r'<script[^>]*>(.*?)</script>', content, re.DOTALL)
if js_matches:
    os.makedirs('frontend/js', exist_ok=True)
    with open('frontend/js/app.js', 'w', encoding='utf-8') as f:
        for match in js_matches:
            if len(match.strip()) > 10:
                f.write(match + '\n')
    # Replace in HTML
    content = re.sub(r'<script[^>]*>.*?</script>', '<script type="module" src="/app/js/app.js"></script>', content, count=1, flags=re.DOTALL)
    content = re.sub(r'<script[^>]*>.*?</script>', '', content, flags=re.DOTALL)

with open('frontend/index.html', 'w', encoding='utf-8') as f:
    f.write(content)

print('Extracted css and js successfully!')
