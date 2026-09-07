// Execute the shipped frontend handlers with a small DOM and HTTP boundary fake.
// Run: node tools/uart_ctrl/test_gui_keyboard.cjs
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');
const elements = new Map();
const element = id => {
  if (!elements.has(id)) elements.set(id, {
    id, value: '', textContent: '', classList: {add() {}, remove() {}, toggle() {}},
    setAttribute() {}, append() {},
  });
  return elements.get(id);
};
const document = {
  getElementById: element, querySelectorAll: () => [],
  createElement: () => element('created'), activeElement: null,
};
const sent = [];
const context = vm.createContext({document, window: {}, console, sent});
const source = fs.readFileSync(path.join(__dirname, 'gui/app.js'), 'utf8');
vm.runInContext(source.replace(/startup\(\)\.catch\([^\n]+\);\s*$/, ''), context);
vm.runInContext(`
post = async (url, payload) => { sent.push({url, ...payload}); return {id: 'ack'}; };
waitForOperation = async () => ({status: 'passed'});
bindEvents();
`, context);
const run = code => vm.runInContext(code, context);
const manifests = ['fpga-demo', 'snake-game', 'dino-game', 'tic-tac-toe', 'tetris-game'];
function ready(selector) {
  const manifest = JSON.parse(fs.readFileSync(path.join(__dirname,
    '../../src/sw/assets/software_images', `${selector}.manifest.json`)));
  context.game = {...manifest.gui, selector};
  run(`app.state = {busy: false, games: [game], game_workflow: {ready:true, active_game:game.selector}};
       app.serverUsable = true; app.selectedGame = game.selector;`);
  document.activeElement = element('gameKeyCapture');
  element('gameKeyCapture').onfocus();
}
async function key(value, code, extras = {}) {
  let prevented = false;
  const event = {key:value, code, target:document.activeElement,
    preventDefault() { prevented = true; }, getModifierState: () => false, ...extras};
  element('gameKeyCapture').onkeydown(event);
  await run('app.gameInputQueue');
  return {event, prevented};
}
(async () => {
  for (const selector of manifests) {
    ready(selector);
    for (const canonical of context.game.accepted_keys) {
      const value = {space:' ', enter:'Enter', backspace:'Backspace'}[canonical] || canonical;
      const code = /^[a-z]$/.test(canonical) ? `Key${canonical.toUpperCase()}` : canonical;
      const before = sent.length;
      assert.equal((await key(value, code)).prevented, true, `${selector}: ${canonical}`);
      assert.equal(sent.length, before + 1);
      assert.equal(sent.at(-1).key, ['space','enter','backspace'].includes(canonical) ? canonical : value);
      element('gameKeyCapture').onkeyup({key:value, code, preventDefault() {}});
      await run('app.gameInputQueue');
      if (selector === 'tetris-game' && canonical === 's') {
        assert.equal(sent.length, before + 2);
        assert.equal(sent[before].action, 'press');
        assert.equal(sent[before + 1].action, 'release');
      }
    }
  }
  ready('tic-tac-toe');
  for (const value of 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz123456789') {
    await key(value, `Key${value.toUpperCase()}`);
    assert.equal(sent.at(-1).key, value);
  }
  // Hebrew layout gives non-ASCII key values at the same physical letter keys.
  for (const [value, code, expected] of [['ש','KeyA','a'], ['ד','KeyS','s'], ['ר','KeyR','r']]) {
    const before = sent.length;
    assert.equal((await key(value, code)).prevented, true, `layout ${code}`);
    assert.equal(sent.length, before + 1);
    assert.equal(sent.at(-1).key, expected);
  }
  await key('ל', 'KeyK', {shiftKey:true});
  assert.equal(sent.at(-1).key, 'K');
  const before = sent.length;
  await key('a', 'KeyA', {ctrlKey:true});
  await key('a', 'KeyA', {isComposing:true});
  await key('a', 'KeyA', {repeat:true});
  assert.equal(sent.length, before);
  element('gameKeyCapture').onblur();
  await key('a', 'KeyA');
  assert.equal(sent.length, before);
  // Clicking an already-focused controller reactivates it after a busy phase.
  element('gameKeyCapture').onclick();
  await key('a', 'KeyA');
  assert.equal(sent.at(-1).key, 'a');
  assert.equal(element('terminalInput').onkeydown, undefined); // no form hijacking
  assert.equal(document.onkeydown, undefined);
  ready('tetris-game');
  await key('s', 'KeyS');
  element('gameKeyCapture').onblur();
  await run('app.gameInputQueue');
  assert.equal(sent.at(-1).action, 'release');
  console.log('PASS: actual GUI handlers, all game keys, layouts, focus, shortcuts, held S');
})().catch(error => { console.error(error); process.exitCode = 1; });
