import re
with open('src/api/v1/templates/dashboard.html', 'r', encoding='utf-8') as f:
    content = f.read()
script_content = content.split('<script>')[1].split('</script>')[0]
lines = script_content.split('\n')
for i, line in enumerate(lines):
    bt = line.count('`')
    if bt > 0:
        print(f'Line {i+1}: {bt} backtick(s): {line.strip()[:80]}')
