import re
with open('src/api/v1/templates/dashboard.html', 'r', encoding='utf-8') as f:
    content = f.read()
script_content = content.split('<script>')[1].split('</script>')[0]
if '</script>' in script_content:
    print('ERROR: </script> inside JS')
    idx = script_content.index('</script>')
    at = script_content[max(0,idx-30):idx+30]
    print(at.encode('unicode_escape').decode())
else:
    print('PASS: no </script> inside JS')
bt = script_content.count('`')
print(f'PASS: backticks {bt} (even={bt%2==0})')
# Remove strings to find 'class' keyword
cleaned = re.sub(r"'[^']*'|\"[^\"]*\"|`[^`]*`", '', script_content)
for i, line in enumerate(cleaned.split('\n')):
    if re.search(r'\bclass\b', line) and 'classList' not in line and 'className' not in line:
        orig = content.splitlines()[i + content.splitlines().index('<script>')]
        print(f'JS class at line {i+1}: {orig.strip()[:100]}')
