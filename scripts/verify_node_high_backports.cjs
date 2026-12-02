const assert = require('node:assert/strict');
const { test } = require('node:test');
const { createRequire } = require('node:module');
const path = require('node:path');
const runtime = process.env.SECURITY_HIGH_RUNTIME || path.resolve(__dirname, '../node_modules/.pnpm/node_modules');
const packages = createRequire(path.join(path.resolve(runtime), 'package.json'));
const braces = packages('braces');
// node-forge-Vertraege entfernt (02.12.2026): einziger Verbraucher war Expo in packages/mobile-app,
// das nicht mehr zum Workspace gehoert. Der Override in package.json haelt reparierte Versionen fest.
for (const method of ['parse', 'compile', 'expand', 'stringify']) {
  test(`braces ${method} rejects deeply nested string before stack exhaustion`, () => {
    assert.throws(() => braces[method]('{'.repeat(4000) + 'x' + '}'.repeat(4000)), /braces AST nesting exceeds 128/);
    assert.throws(() => braces[method]('('.repeat(4000) + 'x' + ')'.repeat(4000)), /braces AST nesting exceeds 128/);
  });
}
for (const method of ['compile', 'expand', 'stringify']) {
  test(`braces ${method} bounds directly supplied AST`, () => {
    const ast = { type: 'root', nodes: [] }; let node = ast;
    for (let i = 0; i < 200; i++) { const child = { type: 'paren', nodes: [] }; node.nodes.push(child); node = child; }
    node.nodes.push({ type: 'text', value: 'x' });
    assert.throws(() => braces[method](ast), /braces AST nesting exceeds 128/);
  });
}
test('normal brace ranges, escaped syntax and malformed patterns retain behavior', () => {
  assert.deepEqual(braces.expand('invoice-{01..03}.{pdf,xml}'), ['invoice-01.pdf', 'invoice-01.xml', 'invoice-02.pdf', 'invoice-02.xml', 'invoice-03.pdf', 'invoice-03.xml']);
  assert.equal(braces.compile('file.{pdf,xml}'), 'file.(pdf|xml)');
  for (const value of ['file.\\{pdf\\}', 'file.{pdf', 'file.(test)', '{a,{b,c}}']) {
    assert.equal(braces.stringify(braces.parse(value, { keepEscaping: true })), value);
  }
  assert.deepEqual(braces.expand('{a,{b,c}}'), ['a', 'b', 'c']);
});
