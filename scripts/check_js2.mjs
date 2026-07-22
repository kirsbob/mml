const chunks = [];
process.stdin.on('data', d => chunks.push(d));
process.stdin.on('end', () => {
    const js = Buffer.concat(chunks).toString('utf-8');
    try {
        // Try node --check equivalent
        require('fs').writeFileSync('/tmp/check.js', js);
        require('child_process').execFileSync('node', ['--check', '/tmp/check.js'], {encoding:'utf8'});
        console.log('JS SYNTAX OK');
    } catch(e) {
        console.log('JSSYNTAX ERROR:', e.stderr ? e.stderr : e.message);
    }
});
