const chunks = [];
process.stdin.on('data', d => chunks.push(d));
process.stdin.on('end', () => {
    const js = Buffer.concat(chunks).toString('utf-8');
    const lines = js.split('\n');
    console.log('Line 7:', JSON.stringify(lines[6]));
    console.log('Line 8:', JSON.stringify(lines[7]).substring(0, 120));
    const m = js.match(/\bclass\b/);
    if (m) {
        const pos = m.index;
        const ctx = js.substring(Math.max(0, pos - 20), pos + 30);
        console.log('First word: class at pos', pos, ':', JSON.stringify(ctx));
    } else {
        console.log('No standalone "class" keyword found');
    }
});
