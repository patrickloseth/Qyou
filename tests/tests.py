"""Browser tests for Qyou: folders, conflicts, PIN, filters and display.
A real folder is used (the browser's private file system), so reading, writing and backups are not simulated.
Usage: python3 tests.py path/to/qyou.html [only-tests-containing]"""
import sys, os, threading, http.server, functools, socketserver, json
from playwright.sync_api import sync_playwright
path = os.path.abspath(sys.argv[1]); only = sys.argv[2] if len(sys.argv) > 2 else ''
class H(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
srv = socketserver.ThreadingTCPServer(('127.0.0.1', 0), functools.partial(H, directory=os.path.dirname(path)))
srv.daemon_threads = True
threading.Thread(target=srv.serve_forever, daemon=True).start()
URL = f'http://127.0.0.1:{srv.server_address[1]}/{os.path.basename(path)}'
INIT = """
localStorage.setItem('qyou.seenVersion','__V__'); localStorage.getItem('qyou.tourSeen') || localStorage.setItem('qyou.tourSeen','1');
window.T = {
  dir: async n => (await navigator.storage.getDirectory()).getDirectoryHandle(n, {create:true}),
  put: async (d, name, data, sub) => { let h = await T.dir(d); if (sub) h = await h.getDirectoryHandle(sub,{create:true}); const w = await (await h.getFileHandle(name,{create:true})).createWritable(); await w.write(typeof data==='string'?data:JSON.stringify(data)); await w.close(); },
  get: async (d, name, sub) => { try { let h = await T.dir(d); if (sub) h = await h.getDirectoryHandle(sub); return await (await (await h.getFileHandle(name)).getFile()).text(); } catch { return null; } },
  ls: async (d, sub) => { try { let h = await T.dir(d); if (sub) h = await h.getDirectoryHandle(sub); const o=[]; for await (const [n] of h.entries()) o.push(n); return o.sort(); } catch { return []; } },
  wait: ms => new Promise(r => setTimeout(r, ms)),
  pick: async n => { window.showDirectoryPicker = async () => T.dir(n); return pickFolder(); },
  tasks: (...a) => a.map(t => ({ id: t, title: t, status: 'active', added: new Date().toISOString() })),
  titles: () => state.tasks.map(x => x.title).join(','),
  dlg: () => $('#sec').open ? $('#sec h2').textContent : '',
  pin: async (pin, enc) => { const dk = rnd(32); state.security = await makeHeader(pin, genRecovery(), dk, enc); SEC.raw = dk; SEC.key = await importDK(dk); save(); await flush(); },
  unlock: async pin => { $('#lock-pin').value = pin; await Promise.race([unlock(), T.wait(6000)]); }
};
"""
import re
INIT = INIT.replace('__V__', re.search(r"const VERSION = '([^']+)'", open(path, encoding='utf-8').read()).group(1))
TESTS = []
def test(name):
    def d(f): TESTS.append((name, f)); return f
    return d
def start(pg, close=True):
    pg.goto(URL); pg.wait_for_timeout(500)
    if close: pg.evaluate("() => { if ($('#welcome').open) $('#welcome').close(); unsavedAck = true; }")
def ev(pg, js): return pg.evaluate("async () => { %s }" % js)

@test('Folder: existing files are opened as they are')
def _(pg):
    start(pg)
    return ev(pg, "await T.put('A','qyou.json',{tasks:T.tasks('own')}); await T.pick('A'); await T.wait(500); return [T.titles()==='own' && JSON.parse(await T.get('A','qyou.json')).tasks.length===1, T.titles()];")
@test('Folder: backups but no qyou.json offers the newest backup')
def _(pg):
    start(pg)
    return ev(pg, """await T.put('A','qyou-daily-2026-01-01-0800.json',{tasks:T.tasks('old')},'backup'); await T.wait(1100); await T.put('A','qyou-daily-2026-01-02-0800.json',{tasks:T.tasks('new1','new2')},'backup');
      const p=T.pick('A'); await T.wait(500); const q=T.dlg(); $('#sec [data-s="go"]').click(); await p; await T.wait(600);
      return [q==='This folder has backups' && T.titles()==='new1,new2' && !!(await T.get('A','qyou.json')), q+' '+T.titles()];""")
@test('Folder: backups but no qyou.json, start empty')
def _(pg):
    start(pg)
    return ev(pg, """await T.put('A','qyou-daily-2026-01-01-0800.json',{tasks:T.tasks('old')},'backup');
      const p=T.pick('A'); await T.wait(500); $('#sec [data-s="cancel"]').click(); await p; await T.wait(600);
      return [state.tasks.length===0 && (await T.ls('A','backup')).includes('qyou-daily-2026-01-01-0800.json'), T.titles()];""")
@test('Folder: changing to an empty folder raises no false conflict')
def _(pg):
    start(pg)
    return ev(pg, """await T.put('A','qyou.json',{tasks:T.tasks('a')}); await T.pick('A'); await T.wait(1500); await T.pick('B'); await T.wait(700);
      const l=await T.ls('B','backup'); return [!l.some(n=>n.includes('conflict')) && JSON.parse(await T.get('B','qyou.json')).tasks.length===1, l.join()+' '+$('#toast').textContent];""")
@test('Folder: unsaved changes never overwrite another folder without asking')
def _(pg):
    start(pg)
    return ev(pg, """await T.put('B','qyou.json',{tasks:T.tasks('bee')}); await T.wait(1200); await T.put('A','qyou.json',{tasks:T.tasks('a')}); await T.pick('A'); await T.wait(600);
      lostAccess(); state.tasks.push(...normalize({tasks:T.tasks('unsaved')}).tasks); save(); await T.wait(500);
      const p=T.pick('B'); await T.wait(700); const q=T.dlg(); if(q){$('#sec [data-s="go"]').click();} await p; await T.wait(600);
      return [q==='Two versions of your tasks', q+' | B: '+JSON.parse(await T.get('B','qyou.json')).tasks.map(x=>x.title)];""")
@test('Folder: notes changed on both sides are not overwritten silently')
def _(pg):
    start(pg)
    return ev(pg, """await T.put('A','qyou.json',{tasks:T.tasks('a'),notes:'x'}); await T.pick('A'); await T.wait(600); lostAccess(); state.notes='mine'; save(); await T.wait(1500);
      const f=JSON.parse(await T.get('A','qyou.json')); f.notes='theirs'; await T.put('A','qyou.json',f);
      const p=T.pick('A'); await T.wait(700); const q=T.dlg(); if(q)$('#sec [data-s="go"]').click(); await p; return [q==='Two versions of your tasks', q];""")
@test('Encryption: conflict copies are encrypted too')
def _(pg):
    start(pg)
    return ev(pg, """await T.put('A','qyou.json',{tasks:T.tasks('secretword')}); await T.pick('A'); await T.wait(500); await T.pin('1234',true); await T.wait(300);
      lostAccess(); const save0=state; state.tasks.push(...normalize({tasks:T.tasks('mine')}).tasks); save(); await T.wait(1500);
      const other=await seal(SEC.key,TE.encode(JSON.stringify({tasks:T.tasks('secretword','theirs')})));
      await T.put('A','qyou.json',{app:'qyou',version:2,encrypted:true,security:state.security,iv:other.iv,data:other.ct});
      const p=T.pick('A'); await T.wait(700); const q=T.dlg(); if(q)$('#sec [data-s="go"]').click(); await p; await T.wait(500);
      const l=(await T.ls('A','backup')).filter(n=>n.includes('conflict')); const tx=l.length?await T.get('A',l[0],'backup'):'';
      return [l.length===1 && !tx.includes('secretword'), l.join()+' '+tx.slice(0,60)];""")
PINLOSS = """await T.put('A','qyou.json',{tasks:T.tasks('a')}); await T.pick('A'); await T.wait(500); await T.pin('1234',%s); await T.wait(300);
      lostAccess(); state.tasks.push(...normalize({tasks:T.tasks('unsaved')}).tasks); save(); await T.wait(600); return 1;"""
for enc in ('false', 'true'):
    @test(f'PIN: changes made while folder access was paused survive a restart (encrypted: {enc})')
    def _(pg, enc=enc):
        start(pg); ev(pg, PINLOSS % enc); start(pg)
        return ev(pg, "await T.unlock('1234'); await T.wait(900); const f=await T.get('A','qyou.json'); return [T.titles()==='a,unsaved', T.titles()+' '+T.dlg()];")
@test('PIN: changes on both sides are asked about after unlocking')
def _(pg):
    start(pg); ev(pg, PINLOSS % 'false')
    ev(pg, "await T.wait(1200); const f=JSON.parse(await T.get('A','qyou.json')); f.tasks.push(...T.tasks('theirs')); await T.put('A','qyou.json',f);"); start(pg)
    return ev(pg, "const p=T.unlock('1234'); await T.wait(2500); const q=T.dlg(); if(q)$('#sec [data-s=\"go\"]').click(); await p; await T.wait(600); const l=(await T.ls('A','backup')).filter(n=>n.includes('conflict')); return [q==='Two versions of your tasks'&&T.titles()==='a,unsaved'&&l.length===1, q+' '+T.titles()+' '+l];")
@test('PIN: auto-lock also works while example tasks are shown')
def _(pg):
    start(pg)
    return ev(pg, "await T.pin('1234',false); enterDemo(); state.settings.lockAfter=1; SANDBOX.state.settings.lockAfter=1; lastActivity=Date.now()-3600e3; await T.wait(16000); return [SEC.locked && !SANDBOX, 'locked '+SEC.locked];")
@test('PIN: a tour never covers the lock screen')
def _(pg):
    start(pg)
    return ev(pg, "await T.pin('1234',false); await startTour('main'); await T.wait(300); await lock(); await T.wait(300); return [SEC.locked && !$('dialog[open]'), String(!!$('dialog[open]'))];")
@test('PIN: loading a backup without a PIN keeps PIN and encryption')
def _(pg):
    start(pg)
    return ev(pg, """await T.pick('A'); await T.pin('1234',true); state.tasks=normalize({tasks:T.tasks('a')}).tasks; save(); await flush();
      const p=loadBackup('b.json',JSON.stringify({tasks:T.tasks('fromfile')})); await T.wait(300); $('#danger-phrase').value='Yes, I understand this will replace all current data'; $('#danger-phrase').oninput(); $('#danger-go').click(); await p; await T.wait(600);
      return [!!state.security && T.titles()==='fromfile' && !(await T.get('A','qyou.json')).includes('fromfile'), T.titles()+' security '+!!state.security];""")
@test('PIN: undoing a loaded backup with another PIN keeps the file readable')
def _(pg):
    start(pg)
    return ev(pg, """await T.pick('A'); await T.pin('9999',true); state.tasks=normalize({tasks:T.tasks('b')}).tasks; const bk=await serialize(true);
      delete state.security; await T.pin('1234',true); state.tasks=normalize({tasks:T.tasks('mine')}).tasks; save(); await flush();
      const p=loadBackup('b.json',bk); await T.wait(300); $('#sec [data-sf="s"]').value='9999'; $('#sec [data-s="go"]').click(); await T.wait(1500);
      $('#danger-phrase').value='Yes, I understand this will replace all current data'; $('#danger-phrase').oninput(); $('#danger-go').click(); await p; await T.wait(300);
      $('#undo-btn').click(); await T.wait(900); const raw=JSON.parse(await T.get('A','qyou.json')); const dk=await openWith(raw.security,'1234',false); let ok=false; try{ok=JSON.parse(TD.decode(await unseal(await importDK(dk),{iv:raw.iv,ct:raw.data}))).tasks[0].title==='mine';}catch{}
      return [ok, 'readable '+ok];""")
@test('Filters: a "not" filter does not mark new tasks with what it leaves out')
def _(pg):
    start(pg)
    return ev(pg, """state.tasks=normalize({tasks:[{id:'a',title:'a',category:'INC',people:['Sam']}]}).tasks; ui.filters=[{dim:'people',value:'Sam',not:true},{dim:'category',value:'INC',not:true}]; ui.showFilter=true; render();
      $('#add-input').value='hello'; updateDetect(); await addTask(); const x=state.tasks.find(t=>t.title==='hello'); return [!x.people.length && x.category==='UNC' && ui.filters.length===2, x.category+x.people];""")
@test('Filters: text filter finds the person a task waits for')
def _(pg):
    start(pg)
    return ev(pg, "const x=normalize({tasks:[{id:'a',title:'a',status:'snoozed',snoozeUntil:'2099-01-01T08:00:00Z',waitingFor:'Sam'}]}).tasks[0]; ui.filters=[{dim:'text',value:'sam'}]; return [matchesFilters(x),''];")
@test('Filters: 3000 tasks with two filters draw quickly')
def _(pg):
    start(pg)
    return ev(pg, "state.tasks=normalize({tasks:Array.from({length:3000},(_,i)=>({id:'t'+i,title:'t'+i,category:i%2?'INC':'DEV',people:['P'+i%40]}))}).tasks; ui.filters=[{dim:'category',value:'INC'},{dim:'people',value:'P3'}]; ui.showFilter=true; const t0=performance.now(); render(); const ms=Math.round(performance.now()-t0); return [ms<400, ms+' ms'];")
@test('Example tasks: filters chosen there are not kept')
def _(pg):
    start(pg)
    ev(pg, "enterDemo(); ui.filters=[{dim:'category',value:'CR'}]; saveUi(); exitDemo();"); start(pg)
    return ev(pg, "return [ui.filters.length===0, JSON.stringify(ui.filters)];")
@test('Snoozed: rows cannot be dragged into a hidden order')
def _(pg):
    start(pg)
    ev(pg, "const s=(t,h)=>({id:t,title:t,status:'snoozed',snoozeUntil:new Date(Date.now()+h*36e5).toISOString()}); state.tasks=normalize({tasks:[s('a',30),s('b',60),s('c',90)]}).tasks; ui.tab='snoozed'; render();")
    b = pg.locator('.task[data-id="a"] .c-task').bounding_box(); pg.mouse.move(b['x']+20, b['y']+8); pg.mouse.down(); pg.wait_for_timeout(450); pg.mouse.move(b['x']+20, b['y']+300, steps=6); pg.mouse.up(); pg.wait_for_timeout(200)
    return ev(pg, "return [T.titles()==='a,b,c', T.titles()];")
@test('Editing: a task coming back from snooze does not wipe what you type')
def _(pg):
    start(pg)
    ev(pg, "state.tasks=normalize({tasks:[{id:'a',title:'a'},{id:'b',title:'b',status:'snoozed',snoozeUntil:new Date(Date.now()+400).toISOString()}]}).tasks; ui.expanded='a'; render(); $('.task[data-id=\"a\"] [data-f=\"note\"]').focus();")
    pg.keyboard.type('half a sentence'); pg.wait_for_timeout(500)
    return ev(pg, "wakeSnoozed(); const v=($('.task[data-id=\"a\"] [data-f=\"note\"]')||{}).value; document.activeElement.blur(); wakeSnoozed(); return [v==='half a sentence' && state.tasks[1].status==='active' && state.tasks[0].note==='half a sentence', v+' '+state.tasks[1].status];")
@test('Files: a broken link in qyou.json does not stop Qyou')
def _(pg):
    start(pg)
    return ev(pg, "try { state=normalize({tasks:[{id:'a',title:'a',links:[null,'x',{url:'https://example.com'}],added:'nonsense'}]}); render(); return [state.tasks[0].links.length===1 && !$('#list').textContent.includes('NaN'), $('.c-age')?.textContent]; } catch(e) { return [false, e.message]; }")
@test('Archive: automatic archiving is not blocked after an undo has expired')
def _(pg):
    start(pg)
    return ev(pg, "toast('x', snapshot()); await T.wait(6400); return [!undoSnap, String(!!undoSnap)];")
@test('Dialogs: a new question waits for the one that is open')
def _(pg):
    start(pg)
    return ev(pg, "let r=[]; secStep({title:'one',action:'OK'}).then(()=>r.push(1)); secStep({title:'two',action:'OK'}).then(()=>r.push(2)); await T.wait(100); const a=T.dlg(); $('#sec [data-s=\"go\"]').click(); await T.wait(200); const b=T.dlg(); if($('#sec').open)$('#sec [data-s=\"go\"]').click(); await T.wait(200); return [a==='one'&&b==='two'&&r.join()==='1,2', a+' '+b+' '+r];")
def drag(pg, large):
    start(pg)
    ev(pg, "state.settings.a11y.large=%s; applyLook(); state.tasks=normalize({tasks:T.tasks('a','b','c','d')}).tasks; render();" % large)
    g = pg.locator('.task[data-id="a"] .grip').bounding_box(); t = pg.locator('.task[data-id="c"]').bounding_box()
    pg.mouse.move(g['x']+4, g['y']+6); pg.mouse.down(); pg.mouse.move(g['x']+4, g['y']+20, steps=3); pg.mouse.move(g['x']+4, t['y']+t['height']*.8, steps=8)
    gh = pg.evaluate("() => { const g=$('.drag-ghost').getBoundingClientRect(); return [g.top, g.height]; }"); y = t['y']+t['height']*.8
    pg.mouse.up(); pg.wait_for_timeout(200)
    r = pg.evaluate("T.titles()")
    return [r == 'b,c,a,d' and gh[0]-2 <= y <= gh[0]+gh[1]+2, f'{r} ghost {gh} pointer {y}']
@test('Drag and drop')
def _(pg): return drag(pg, 'false')
@test('Drag and drop with Larger text')
def _(pg): return drag(pg, 'true')
@test('Report mode with Larger text: marks sit on what was clicked')
def _(pg):
    start(pg)
    ev(pg, "state.settings.a11y.large=true; applyLook(); state.tasks=normalize({tasks:T.tasks('a','b','c')}).tasks; render(); openReport(); startMarking();")
    b = pg.locator('.task[data-id="b"] .c-task').bounding_box(); pg.mouse.move(b['x']+20, b['y']+8); pg.mouse.click(b['x']+20, b['y']+8); pg.wait_for_timeout(150)
    m = pg.locator('#marks .mark').bounding_box()
    d = [abs(m[k]-b[k]) for k in ('x', 'y', 'width', 'height')]
    return [max(d) < 12, str(d)]
@test('Languages: labels for screen readers are translated')
def _(pg):
    start(pg)
    return ev(pg, "LANG={code:'nb',language:'Norsk',locale:'nb-NO',strings:{'Close (Esc)':'Lukk (Esc)'}}; applyStatic(); return [$('#cfg-close').getAttribute('aria-label')==='Lukk (Esc)', $('#cfg-close').getAttribute('aria-label')];")
@test('Undo with Ctrl+Z while it is on offer')
def _(pg):
    start(pg)
    ev(pg, "state.tasks=normalize({tasks:T.tasks('a','b')}).tasks; render(); setCursor('a',true,true);"); pg.keyboard.press('x'); pg.wait_for_timeout(100)
    d = pg.evaluate("state.tasks[0].status"); pg.keyboard.press('Control+z'); pg.wait_for_timeout(150)
    return ev(pg, "return ['%s'==='done' && state.tasks[0].status==='active', '%s '+state.tasks[0].status];" % (d, d))

@test('Filters: a person filter in Queue also shows snoozed tasks that wait for them')
def _(pg):
    start(pg)
    return ev(pg, '''const z='2099-01-01T08:00:00Z'; state.tasks=normalize({tasks:[{id:'a',title:'a',people:['Kim']},{id:'b',title:'b',status:'snoozed',snoozeUntil:z,waitingFor:'Sam'},{id:'c',title:'c',status:'snoozed',snoozeUntil:z,waitingFor:'Kim',people:['Kim']},{id:'d',title:'d',status:'snoozed',snoozeUntil:z,people:['Sam']}]}).tasks; ui.showFilter=true; render();
      const opts=[...$('.fsel').options].map(o=>o.textContent).filter(o=>/Kim|Sam/.test(o)).join(); const s=$('.fsel'); s.value='people::Sam'; s.dispatchEvent(new Event('change',{bubbles:true}));
      const sam=visibleTasks().map(x=>x.id).join(''); ui.filters[0].not=true; render(); const not=visibleTasks().map(x=>x.id).join('');
      return [opts==='Person: Kim (2),Person: Sam (1)' && sam==='b' && not==='a', opts+' '+sam+' '+not];''')
SETTINGS = "for (const [k] of CFG_TABS) { ui.cfgTab=k; renderCfg(); $$('#cfg-body button[data-x]').forEach(b => names.add(b.dataset.x)); }"
@test('Settings: every button has an action')
def _(pg):
    start(pg)
    return ev(pg, "await T.pick('A'); const names=new Set(); state.fields=normalize({fields:[{name:'f',values:[{name:'v'}]}]}).fields; $('#cfg').showModal(); " + SETTINGS + " await T.pin('1234',false); " + SETTINGS + " await T.pin('1234',true); LANG={code:'xx',language:'X',strings:{}}; " + SETTINGS + " const miss=[...names].filter(x=>!/^(src|tp)-/.test(x) && typeof CFG_ACTIONS[x]!=='function'); return [names.size>30 && !miss.length, names.size+' '+miss];")
@test('Settings: categories and fields can be moved and removed, with undo')
def _(pg):
    start(pg)
    return ev(pg, '''state.fields=normalize({fields:[{id:'f1',name:'Area',values:[{name:'North'}]}]}).fields; state.tasks=normalize({fields:state.fields,tasks:[{id:'a',title:'a',category:'ISS',fields:{f1:'North'}}]}).tasks; openCfg('setup');
      $('.cat-row[data-code="ISS"] [data-x="cat-up"]').click(); const moved=state.categories[0].code; $('.cat-row[data-code="ISS"] [data-x="cat-remove"]').click(); const rem=state.tasks[0].category; await runUndo(); const back=state.tasks[0].category;
      openSec.setup='Your own fields'; renderCfg(); $('[data-x="val-remove"]').click(); const v=state.tasks[0].fields.f1; await runUndo(); renderCfg(); $('[data-x="field-remove"]').click(); const f=state.fields.length; await runUndo();
      return [moved==='ISS'&&rem==='UNC'&&back==='ISS'&&v===undefined&&f===0&&state.tasks[0].fields.f1==='North',[moved,rem,back,v,f].join()];''')
@test('Archive: tasks go to the archive and come back')
def _(pg):
    start(pg)
    return ev(pg, '''await T.put('A','qyou.json',{tasks:[{id:'a',title:'a',status:'done',doneAt:'2026-01-02T10:00:00Z'},{id:'b',title:'b'}]}); await T.pick('A'); await T.wait(900); const f=JSON.parse(await T.get('A','qyou-archive.json')); const left=T.titles();
      await openArchive(); $('#arch-body [data-a="reopen"]').click(); await T.wait(900); const g=JSON.parse(await T.get('A','qyou-archive.json')); return [f.tasks.length===1&&left==='b'&&g.tasks.length===0&&state.tasks.length===2, f.tasks.length+left+g.tasks.length+T.titles()];''')
@test('Export: a list with a password can be imported again')
def _(pg):
    start(pg)
    return ev(pg, '''let file=null; download=(n,tx)=>{file=new File([tx],n);}; const t1=normalize({tasks:T.tasks('secretword')}).tasks; await exportList(t1,'ABCD-EFGH'); const tx=await file.text(); const p=openImport(file); await T.wait(200); $('#sec [data-sf="pw"]').value='abcdefgh'; $('#sec [data-s="go"]').click(); await p; $('#imp-go').click(); return [!tx.includes('secretword')&&T.titles()==='secretword', T.titles()];''')
@test('Keyboard: Chinese and Korean input, and shortcuts on a Greek keyboard')
def _(pg):
    start(pg)
    return ev(pg, '''state.tasks=normalize({tasks:T.tasks('a')}).tasks; render(); showAdd(true); const i=$('#add-input'); i.value='abc';
      const key=(el,o)=>el.dispatchEvent(new KeyboardEvent('keydown',{bubbles:true,cancelable:true,...o}));
      key(i,{key:'Enter',isComposing:true}); const during=state.tasks.length; key(i,{key:'Escape',isComposing:true}); const kept=i.value; key(i,{key:'Enter'}); await T.wait(100); const after=state.tasks.length;
      i.blur(); showAdd(false); key(document.body,{key:'\u03bd',code:'KeyN'}); const greek=ui.showAdd; $('#add-input').blur(); showAdd(false); key(document.body,{key:'\u00f8',code:'Semicolon'});
      return [during===1&&kept==='abc'&&after===2&&greek===true&&!ui.showAdd, [during,kept,after,greek,ui.showAdd].join()];''')
@test('Language: the choice is remembered, also with a PIN, in the examples and in a folder with other settings')
def _(pg):
    start(pg); out = []
    lang = """const file=()=>new File([JSON.stringify({code:'xx',language:'X',locale:'en-GB',strings:{Queue:'KQ'}})],'l.json');"""
    def again(): pg.wait_for_timeout(900); pg.goto(URL); pg.wait_for_timeout(1000); out.append(pg.evaluate("$('#tabs').innerText.includes('KQ')"))
    ev(pg, lang+"await T.put('A','qyou.json',{tasks:[{id:'b',title:'b'}]}); await importLanguage(file()); await T.pick('A');"); again()
    ev(pg, "await setLanguage('en');"); again()
    ev(pg, lang+"enterDemo(); await importLanguage(file()); exitDemo();"); again()
    ev(pg, "await T.pin('1234', true);"); again()
    ev(pg, "await T.unlock('1234');"); out.append(pg.evaluate("$('#tabs').innerText.includes('KQ')"))
    ev(pg, "localStorage.removeItem('qyou.lang');"); again(); ev(pg, "await T.unlock('1234');"); out.append(pg.evaluate("$('#tabs').innerText.includes('KQ')"))
    return [out == [True, False, True, True, True, False, True], str(out)]
@test('Settings: every choice reaches qyou.json, the look chosen in the examples too, and nothing is lost before the folder is available')
def _(pg):
    start(pg); out = []
    ev(pg, """await T.pick('A'); $('#cfg').showModal();
      for (const [x,v,k] of [['theme','dark'],['a11y',true,'large'],['pp-col','#112233'],['lk-col','#223344'],['untouched','11'],['hide-people',false],['sn-later','14:30'],['sn-morning','07:15'],['arch-days','45'],['bk-hourly','5'],['bk-daily','12']])
        for (const [tab] of CFG_TABS) { ui.cfgTab=tab; renderCfg(); const el=$('#cfg-body [data-x="'+x+'"]'+(k?'[data-k="'+k+'"]':'')); if(!el) continue; if(el.type==='checkbox') el.checked=v; else el.value=v; el.dispatchEvent(new Event('change',{bubbles:true})); break; }
      $('#cfg').close();""")
    pg.wait_for_timeout(900)
    s = json.loads(ev(pg, "return await T.get('A','qyou.json');"))['settings']
    out.append([s[k] for k in ('theme','peopleColor','linkColor','untouchedDays','hideOtherPeople','snoozeLater','snoozeMorning','archiveAfter')] + [s['a11y']['large'], s['backups']] == ['dark','#112233','#223344',11,False,'14:30','07:15',45,True,{'hourly':5,'daily':12}])
    ev(pg, "enterDemo(); state.settings.theme='light'; state.settings.a11y.contrast=true; exitDemo();"); pg.wait_for_timeout(900); pg.goto(URL); pg.wait_for_timeout(1000)
    out.append(ev(pg, "return state.settings.theme==='light' && state.settings.a11y.contrast;"))
    ev(pg, "mode='local'; state.settings.untouchedDays=22; save();"); pg.wait_for_timeout(500); pg.goto(URL); pg.wait_for_timeout(1000)
    out.append(ev(pg, "return state.settings.untouchedDays===22;"))
    return [all(out), str(out)]
@test('Tours: every step and every Show me points at what it is about')
def _(pg):
    start(pg); bad = []
    ev(pg, "state.settings.a11y.motion=true; applyLook();")
    want = {'quick':'#hint-quick','person':'.pp','field':'.fp','wait':'.nn-who','snooze':'[data-sec="snooze"]','backlog':'[data-sec="backlog"]','reorder':'.c-move','copy':'#copy-list','bulk':'#bulk-edit','template':'#tpl-btn','done':'[data-act="done"]','notes':'#notes','meeting':'#meeting-on','archive':'[data-act="arch-show"]'}
    hit = """sel => { const h=$('#tour-hole').getBoundingClientRect(); return $('#tour-narrow').hidden && !$('#tour-hole').classList.contains('none') &&
      (!sel || $$(sel).some(e => { const q=e.getBoundingClientRect(); return q.width && Math.abs(q.left-h.left-6)<3 && Math.abs(q.top-h.top-6)<3 && Math.abs(q.width-h.width+12)<4; })); }"""
    for f in pg.evaluate("FEATS.filter(f=>f[0]!=='tour').map(f=>f[0])"):
        pg.evaluate("i=>{openCfg('shortcuts');showMe(i)}", f); pg.wait_for_timeout(260)
        if not pg.evaluate(hit, want.get(f, '')): bad.append(f)
        pg.evaluate("()=>endTour()"); pg.wait_for_timeout(120); pg.evaluate("()=>$$('dialog[open]').forEach(d=>d.close())"); pg.wait_for_timeout(60)
    for name in ('main','more','settings'):
        pg.evaluate("n=>{startTour(n)}", name); pg.wait_for_timeout(260)
        for i in range(pg.evaluate("TOUR.steps.length")):
            if pg.evaluate("!!TOUR.steps[TOUR.i].sel") and not pg.evaluate(hit, ''): bad.append(name+str(i))
            if i < pg.evaluate("TOUR.steps.length")-1: pg.click('#tour-next'); pg.wait_for_timeout(120)
        pg.evaluate("()=>{TOUR.wasDemo=true; endTour(); if(SANDBOX) exitDemo();}"); pg.wait_for_timeout(120); pg.evaluate("()=>$$('dialog[open]').forEach(d=>d.close())")
    return [not bad and pg.evaluate("!NN && !SANDBOX"), str(bad)]
@test('Language: g and the switch go between English and your language, and the choice is kept')
def _(pg):
    start(pg); out = []
    on = "$('#tabs').innerText.includes('KQ')"
    ev(pg, "await importLanguage(new File([JSON.stringify({code:'xx',language:'X',locale:'en-GB',strings:{Queue:'KQ'}})],'l.json')); document.activeElement.blur();"); out.append(pg.evaluate(on))
    pg.keyboard.press('g'); pg.wait_for_timeout(300); out.append(pg.evaluate(on))
    pg.wait_for_timeout(500); pg.goto(URL); pg.wait_for_timeout(600); pg.evaluate("()=>{unsavedAck=true; $$('dialog[open]').forEach(d=>d.close());}"); out.append(pg.evaluate(on))
    pg.keyboard.press('g'); pg.wait_for_timeout(300); out.append(pg.evaluate(on))
    pg.wait_for_timeout(500); pg.goto(URL); pg.wait_for_timeout(600); pg.evaluate("()=>{unsavedAck=true; $$('dialog[open]').forEach(d=>d.close());}"); out.append(pg.evaluate(on))
    ev(pg, "openSec.settings='Language'; openCfg('settings');"); pg.click('#lang-on'); pg.wait_for_timeout(300); out.append(pg.evaluate(on)); out.append(pg.evaluate("document.activeElement.id==='lang-on' && !$('#lang-on').checked"))
    pg.select_option('#lang-sel','xx'); pg.wait_for_timeout(300); out.append(pg.evaluate(on))
    ev(pg, "useEnglish(true); state.settings.language='en'; availableLangs=[]; $('#cfg').close(); showLanguage();"); pg.keyboard.press('g'); pg.wait_for_timeout(300)
    out.append(pg.evaluate("$('#cfg').open && !!$('#lang-sel') && !$('#lang-on')"))
    return [out == [True, False, False, True, True, False, True, True, True], str(out)]
@test('Security: files from others cannot run code or stop Qyou')
def _(pg):
    start(pg)
    return ev(pg, """const P='"><img src="data:," class="pwn" onerror="window.PWN=1">', bad=[]; const look=async w=>{ await T.wait(60); if(window.PWN||$('.pwn')) bad.push(w); window.PWN=0; $$('.pwn').forEach(e=>e.remove()); };
      const strings={}; allStrings().forEach(k=>strings[k]=P); const file=o=>new File([JSON.stringify(o)],'l.json');
      const show=async w=>{ for(const [k] of TABS){ ui.tab=k; render(); await look(w+' '+k); } for(const x of state.tasks.slice(0,8)){ ui.tab='all'; ui.expanded=x.id; render(); await look(w+' task'); } ui.expanded=null;
        for(const [k] of CFG_TABS){ openCfg(k); await look(w+' settings '+k); } $('#cfg').close(); };
      state=normalize(demoData().state); state.tasks[0].added=new Date(Date.now()-40*864e5).toISOString(); state.tasks[1].added=new Date(Date.now()-3*36e5).toISOString();
      await importLanguage(file({code:'xx',language:P,locale:P,strings})); if($('#cfg').open) $('#cfg').close(); await show('language');
      await importLanguage(file({code:'xx',language:'X',locale:'not a locale',strings:{Queue:{a:1}}})); if($('#cfg').open) $('#cfg').close(); render();
      LANG=null; const s=JSON.parse(JSON.stringify(demoData().state)); s.settings={...(s.settings||{}),backups:{hourly:P,daily:P},untouchedDays:P,snoozeLater:P,peopleColor:P,sources:[P],colWidths:{task:P},sourceColors:{[P]:P}}; s.tasks.forEach(x=>{ x.title=P; x.key=P; x.url='javascript:window.PWN=1'; x.links=[{url:'javascript:window.PWN=1',title:P}]; x.people=[P]; });
      state=normalize(s); await show('backup'); if($('a[href^="javascript"]')) bad.push('javascript link'); return [bad.length===0, bad.join(', ')];""")

if __name__ == '__main__':
    bad = 0; n = 0
    with sync_playwright() as p:
        b = p.chromium.launch()
        for name, f in TESTS:
            if only.lower() not in name.lower(): continue
            n += 1; ctx = b.new_context(viewport={'width': 1300, 'height': 850}); ctx.add_init_script(INIT); pg = ctx.new_page(); errs = []
            pg.on('pageerror', lambda e: errs.append(str(e))); pg.on('dialog', lambda d: d.accept())
            try: ok, why = f(pg)
            except Exception as e: ok, why = False, 'test error: ' + str(e).split('\n')[0][:200]
            if errs: ok = False; why = f'{why} page errors: {errs[:2]}'
            if not ok: bad += 1
            print('ok  ' if ok else 'FAIL', name, '' if ok else '— ' + str(why)[:260], flush=True)
            ctx.close()
        b.close()
    print(f'{n - bad} of {n} passed'); sys.exit(bad > 0)
