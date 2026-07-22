import re
with open('src/api/v1/templates/dashboard.html', 'r', encoding='utf-8') as f:
    c = f.read()
s = c.split('<script>')[1].split('</script>')[0]
print('Backticks:', s.count('`'), '(even:', s.count('`') % 2 == 0, ')')
with open('C:/Users/Wu/AppData/Local/Temp/opencode/dashboard_check.js', 'w', encoding='utf-8') as f:
    f.write(s)
print('Written OK')
