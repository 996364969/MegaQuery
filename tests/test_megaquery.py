"""Offline regression suite. Run python -B -m unittest discover -s tests -v."""
import hashlib
import json
import os
import shutil
import unittest
from datetime import datetime, timezone
from pathlib import Path

from playwright.sync_api import sync_playwright, expect

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = (ROOT / "mega_query.user.js").read_text()
HARNESS = Path(__file__).with_name("harness.js").read_text()
APP = os.getenv("POKECATCH_SOURCE")
EXPORT = """window.mqTest={BUILD,run:runUGJob,compileUGWorker,shinyInfo,captureText,query,readSave,
  wildNaturalRate,farmBlock,ugNumbers,ugTrack,ugTotals,ugMilestones,ugPoolKey,ugDay,
  mqReadKept,mqFriends,mqFriendRoster};"""
URL = "https://pokecatch-online.app/"


class MegaQuery(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.runtime = sync_playwright().start()
        cls.browser = cls.runtime.chromium.launch(executable_path=shutil.which("chromium"))

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.runtime.stop()

    def setUp(self):
        self.context = self.browser.new_context()
        self.page = self.context.new_page()
        self.page.set_default_timeout(6000)
        self.errors = []
        self.page.on("pageerror", lambda e: self.errors.append(str(e)))
        self.page.route("**/*", lambda route: route.fulfill(
            content_type="text/html", body='<body><main id="screen-map" class="active"></main></body>'))
        self.page.clock.set_fixed_time(datetime(2026, 12, 28, 10, tzinfo=timezone.utc))
        self.page.goto(URL)
        self.js = self.page.evaluate

    def tearDown(self):
        self.context.close()
        self.assertFalse(self.errors)

    def load(self, save=None):
        if save is not None:
            self.js("s=>localStorage.setItem('gachamon-save-v1', JSON.stringify(s))", save)
        self.page.add_script_tag(content=SCRIPT.replace("if(mqStandalone)return mqAwayWindow();",
                                                       EXPORT + "if(mqStandalone)return mqAwayWindow();"))
        self.page.add_script_tag(content=HARNESS)

    def open_panel(self):
        panel = self.page.locator("[data-mega-version]")
        panel.locator(":scope > :last-child").click()
        return panel

    def open_under(self):
        panel = self.open_panel()
        panel.get_by_text("地下通道", exact=True).click()
        return panel

    def test_dex_and_berry(self):
        self.load()
        result = self.js("""async()=>{
          const s=await fixture();
          s.dex=Object.fromEntries(Array.from({length:100},(_,i)=>[i===49?20101:i+152,{caught:1}]));
          const prefs={region:'johto',berry:'off',target:''};
          const sh=mq.shinyInfo(s,prefs);
          const game=await runJob('probe',s,{},`
            load(save,now);const rate=G.shinyRate('johto');
            let n=save.wildN;while(n<40000&&G.fixedRoll('wild',n,0)>=rate)n++;
            return [rate,n-save.wildN+1];
          `);
          const dex=Object.fromEntries(Array.from({length:72},(_,i)=>[i+650,1]));
          delete dex[710];dex[71001]=1;
          const alt=mq.wildNaturalRate(dex,'kalos');
          delete dex[719];dex[77191]=1;
          const mega=mq.wildNaturalRate(dex,'kalos');
          s.trainer.id=31;s.wildN=1579;s.buffs.capture={key:'razz-berry',until:now+1000};
          const hit=mq.shinyInfo(s,{...prefs,region:'kanto',target:'1'},now);
          return [[sh.natural,sh.next],game,alt,mega,hit.razz,mq.captureText(hit.points[0],hit.target)];
        }""")
        self.assertEqual(result, [[1/1024, 67], [1/1024, 67], 1/1024, 1/2048, True, "普通果可抓"])

    def test_shiny_restart_guard_and_raid_counter(self):
        self.load()
        result = self.js("""async()=>{
          const s=await fixture(),a=s.adv;
          a.chapter=31;a.node=1;a.pending=null;
          a.nodes=['Route 101','Routes 102-103'].map(name=>({type:'wild',ch:31,name}));
          const r={keys:['sceptilite'],method:'wild',active:true,name:'Route 101',ch:31};
          const reasons=[{}, {enemy:{shiny:true}}, {enemies:[{}, {shiny:true}]}].map(fields=>{
            a.battle={kind:'wild',...fields};return mq.farmBlock(s,{},r,now);
          });
          a.zone={mch:'slowbronite'};s.mega.r={slowbronite:7};
          const q=mq.query(s,[mq.BUILD]);
          return [reasons,q.raid,q.versionKnown];
        }""")
        self.assertEqual(result[0][0], "")
        self.assertTrue(all("闪光" in x for x in result[0][1:]))
        self.assertIn("累计挑战 7 次", result[1])
        self.assertIn("按连胜", result[1])
        self.assertTrue(result[2])

    def test_dispatch_log_and_milestones(self):
        self.load()
        result = self.js("""async()=>{
          const s=await fixture(),u=s.under;
          for(let i=1;i<=9;i++){
            const t=trip(i);if(i===6)t.team.reverse();
            u.sent=i;u.slots=[t];mq.ugTrack(structuredClone(s));
          }
          const rows=mq.ugTrack(structuredClone(s));
          return [rows.length,rows[5].team,mq.ugTotals(rows).geodes[3],
            mq.ugNumbers(rows.filter(r=>r.number!==6),9),
            mq.ugMilestones({},210),mq.ugMilestones({100:1},210),mq.ugMilestones({},200,205)];
        }""")
        self.assertEqual(result[:4], [9, ["c6", "b6", "a6"], 9, [1,2,3,4,5,7,8,9]])
        self.assertIn("×2", result[4])
        self.assertIn("×1", result[5])
        self.assertEqual(result[6], "")

    def test_engine_and_guide(self):
        self.load()
        result = self.js("""async()=>{
          const s=await fixture();
          const p=await runJob('plan',s,{goal:'reward',depth:'mobile'});
          const tiers=await runJob('probe',s,{},`
            load(save,now);const [a,b]=G.S.mons;a.level=99;b.rank=3;
            return [priorityTier(a),priorityTier(b),typeof UG.mqPools,typeof ns.MegaChapters.bothFound];
          `);
          return [p.guide.tried,p.verification,p.slots.map(r=>r.floors),tiers];
        }""")
        self.assertGreater(result[0], 0)
        self.assertTrue(result[1]["path"])
        self.assertEqual(result[1]["checked"], 2)
        self.assertEqual(result[2], [249, 292])
        self.assertLess(result[3][0], result[3][1])
        self.assertEqual(result[3][2:], ["function", "function"])

    @unittest.skipUnless(APP, "Optional comparison requires POKECATCH_SOURCE")
    def test_uploaded_engine_matches_embedded(self):
        bundle = json.loads(Path(APP).read_text())
        src = next(f["source"] for f in bundle["files"] if f["url"].endswith("/app.a01ad7ce1a.js"))
        self.assertEqual(hashlib.sha256(src.encode()).hexdigest(),
                         "a01ad7ce1a7f443b350689f72798802ebdee72b76c618d8e12c45731b1923ee4")
        self.load()
        results = self.js("""async src=>{
          const s=await fixture(),out=[];
          for(const version of [src,null]){
            const p=await runJob('plan',s,{goal:'reward',depth:'mobile'},'',version);
            const r=await runJob('inspect',s,{},'',version);
            out.push([p.guide.tried,p.verification,p.slots.map(x=>[x.theme,x.floors,x.loot]),
              r.radar.runs.map(run=>[run.n,Array.from(run.rows[0].drops)])]);
          }
          return out;
        }""", src)
        self.assertGreater(results[0][0], 0)
        self.assertEqual(len(results[0][3]), 12)
        self.assertEqual(*results)

    def test_offline(self):
        self.load()
        result = self.js("""async()=>{
          const s=await fixture();putSave(s);
          return new Promise((resolve,reject)=>mq.run('offline',s,{minutes:15,mode:'full'},d=>{
            if(d.kind==='error')reject(Error(d.message));
            if(d.kind==='result')resolve([d.value.steps,d.value.span,d.value.at,
              localStorage.getItem(saveKey)===JSON.stringify(s)]);
          }));
        }""")
        self.assertGreater(result[0], 0)
        self.assertEqual(result[1:], [900000,900000,True])

    def test_delayed_save(self):
        self.page.clock.install()
        self.page.add_script_tag(content=SCRIPT)
        self.page.clock.run_for(21000)
        self.js("localStorage.setItem('gachamon-save-v1',JSON.stringify({mons:[]}))")
        self.page.clock.run_for(10000)
        panel = self.page.locator("[data-mega-version]")
        self.assertEqual(panel.count(), 1)
        self.assertEqual(panel.get_attribute("data-mega-version"), "3.25.6")
        self.assertTrue(SCRIPT.startswith((ROOT / "mega_query.meta.js").read_text()))

    def test_quota_and_partial_completion(self):
        self.load()
        self.js("""async()=>{
          const s=await fixture();s.under.sent=6;putSave(s);
        }""")
        panel = self.open_under()
        panel.get_by_label("自定义主题次数", exact=False).check()
        crystal = panel.get_by_label("水晶 剩余次数")
        industrial = panel.get_by_label("工业 剩余次数")
        crystal.select_option("2")
        industrial.select_option("2")
        expect(panel.get_by_label("低收益换洞", exact=False)).to_be_disabled()
        self.js("""()=>{
          const s=mq.readSave();s.under.sent++;s.under.n++;s.under.slots=[trip(7)];
          putSave(s);
        }""")
        expect(crystal).to_have_value("1")
        expect(industrial).to_have_value("2")
        self.page.reload()
        self.load()
        self.js("""()=>{
          const s=mq.readSave(),day=mq.ugDay(),build=mq.BUILD;
          localStorage.setItem('mq:daily-plan:v3|2|1700000000000',JSON.stringify({
            day,rules:build,build,anchor:{},settings:{goal:'reward',depth:'fast'},
            result:{day,slots:[],goal:'reward',quota:{crystal:0},mode:'local'}
          }));
        }""")
        panel = self.open_under()
        expect(panel).to_contain_text("本方案已派完 · 今日还剩 3 次")
        self.assertNotIn("今日已派完", panel.inner_text())

    def test_reward_pool_and_locked_plan(self):
        self.load()
        self.js("async()=>putSave(await fixture())")
        panel = self.open_under()
        panel.get_by_label("计算量").select_option("fast")
        panel.get_by_text("全天排队", exact=True).click()
        expect(panel).to_contain_text("方案已锁定", timeout=60000)
        expect(panel).to_contain_text("额外传说晶洞 ×2")
        panel.locator("[data-mq-forecast-toggle]").click()
        panel.get_by_role("button", name="开始预测", exact=True).click()
        expect(panel.locator(".mq-trip")).to_have_count(12, timeout=15000)
        self.js("()=>{const s=mq.readSave();s.wb={live:1};putSave(s)}")
        expect(panel).to_contain_text("奖励池已变化")
        expect(panel).to_contain_text("以下是旧结果")
        self.assertTrue(self.js("""()=>{
          const old=JSON.parse(localStorage.getItem('mq:daily-plan:v3|2|1700000000000'));
          return old.result.slots.length===2 && old.anchor.pool!==mq.ugPoolKey(mq.readSave());
        }"""))

    def test_tomorrow_cache_and_switch(self):
        self.load()
        self.js("async()=>putSave(await fixture())")
        panel = self.open_under()
        panel.get_by_label("计算量").select_option("fast")
        panel.get_by_text("明日预演", exact=True).click()
        panel.get_by_text("预演 10 队", exact=True).click()
        expect(panel).to_contain_text("明日预计收益", timeout=60000)
        panel.get_by_text("今日排队", exact=True).click()
        expect(panel).not_to_contain_text("明日预计收益")
        panel.get_by_text("明日预演", exact=True).click()
        expect(panel).to_contain_text("明日预计收益")
        expect(panel).not_to_contain_text("旧结果")
        self.js("""()=>{
          const s=mq.readSave();s.under.n++;s.under.sent++;
          const t=trip(9);t.end=now+86400000;s.under.slots=[t];putSave(s);
        }""")
        expect(panel).to_contain_text("以下为旧结果")
        self.assertNotIn("一键填充", panel.inner_text())
        self.assertNotIn("回收第", panel.inner_text())

    def test_tomorrow_full_day_with_carry(self):
        self.load()
        result = self.js("""async()=>{
          const s=await fixture(),u=s.under;
          s.mons=[...s.mons,...Array.from({length:24},(_,i)=>({
            uid:'x'+i,id:i+1,shiny:false,rank:3,level:100,xp:0,reg:'sinnoh'
          }))];
          u.sent=10;u.n=20;
          const t=trip(10);t.end=now+15*3600000;t.mons=t.team.map((uid,i)=>({...s.mons[i],uid}));
          u.slots=[t];u.next[0]='industrial';
          const p=await runJob('tomorrow',s,{depth:'mobile',goal:'reward',ahead:0});
          const ids=p.slots.flatMap(r=>r.team.map(m=>m.uid));
          return [p.slots.length,p.verification.checked,p.tomorrow.carry,p.n,
            new Set(ids).size,p.slots.every(r=>r.bay!==0||r.at>=t.end),
            t.team.some(uid=>ids.includes(uid))];
        }""")
        self.assertEqual(result, [10,10,1,20,30,True,False])

    def test_shiny_in_second_enemy_disables_refresh(self):
        self.load()
        self.js("""async()=>{
          const s=await fixture(),a=s.adv;
          a.chapter=31;a.node=1;a.pending=null;
          a.nodes=['Route 101','Routes 102-103'].map(name=>({type:'wild',ch:31,name}));
          a.battle={kind:'wild',enemies:[{}, {shiny:true}]};putSave(s);
        }""")
        panel = self.open_panel()
        restart = panel.locator('.mq-restart[title*="101号道路"]')
        expect(restart).to_be_disabled()
        self.assertIn("遇到闪光", restart.get_attribute("title"))

    # Simulate only the worker's completion time. The page, navigation and locks are real.
    AWAY_SCRIPT = SCRIPT.replace('function runUGJob(kind,save,opts,update){', """
      function runUGJob(kind,save,opts,update){
        if(kind==='offline'){
          const tick=save.lastTick;
          const job={tick,opts,cancelled:false,finish:()=>update({kind:'result',engine:BUILD,label:'内置 0.6.351',
            value:{tick,events:[{id:25,shiny:true,at:60000}],ordinary:[],at:60000,
              steps:10,battles:2,captures:1,money:20,items:0}})};
          (window.jobs??=[]).push(job);
          return ()=>{job.cancelled=true};
        }
    """)
    TITLE = """()=>{
      document.head.insertAdjacentHTML('beforeend','<script type="text/plain" src="/bundle/app.a01ad7ce1a.js"></script>');
      document.body.classList.add('launching','titled');
      document.body.insertAdjacentHTML('beforeend','<div class="title-fx"><button class="ti-go">继续</button></div>');
      window.clicks=0;
      document.querySelector('.ti-go').onclick=()=>{
        window.clicks++;
        document.querySelector('.title-fx').style.pointerEvents='none';
      };
    }"""

    def setup_away(self, state="title"):
        self.js("""()=>{
          window.initialSave=JSON.stringify({lastTick:Date.now(),trainer:{id:2,since:100},
            mons:[{uid:'x',id:6,level:100}],team:['x']});
          localStorage.setItem('gachamon-save-v1',initialSave);
          window.fetch=()=>new Promise(r=>window.finishSync=()=>r(new Response('{}')));
        }""")
        if state == "title":
            self.js(self.TITLE)
        elif state == "unknown":
            self.js("document.querySelector('#screen-map').remove()")
        self.page.add_script_tag(content=self.AWAY_SCRIPT)
        panel = self.open_panel()
        panel.get_by_role("tab", name="离线预测").click()
        return panel.locator(".mq-away")

    def away_tick(self, seconds):
        self.page.clock.set_fixed_time(datetime(2026, 12, 28, 10, 0, seconds, tzinfo=timezone.utc))
        self.js("""async()=>{
          document.dispatchEvent(new Event('visibilitychange'));
          await navigator.locks.query();
        }""")

    def test_inline_prediction_sync_change_and_enter(self):
        ui = self.setup_away()
        expect(ui.locator(".mq-actions button")).to_have_count(1)
        self.js("void fetch('https://qglircqqrtgdvxawisoz.supabase.co/rest/v1/rpc/cloud_load')")
        ui.get_by_role("button", name="开始预测").click()
        expect(ui).to_contain_text("正在同步存档")
        self.away_tick(5)
        self.assertFalse(self.js("!!window.jobs"))
        self.js("finishSync()")
        self.away_tick(6)
        self.away_tick(7)
        self.away_tick(8)
        self.assertFalse(self.js("!!window.jobs"))
        self.away_tick(9)
        self.assertEqual(self.js("jobs.length"), 1)
        # No storage event for a write by this same tab. The stale callback must be discarded.
        self.js("""async()=>{
          const save=JSON.parse(initialSave);save.lastTick+=3000;
          localStorage.setItem('gachamon-save-v1',JSON.stringify(save));
          await jobs[0].finish();
        }""")
        expect(ui.locator(".mq-event")).to_have_count(0)
        self.away_tick(10)
        self.away_tick(11)
        self.away_tick(13)
        self.assertEqual(self.js("jobs[1].tick-jobs[0].tick"), 3000)
        self.js("jobs[1].finish()")
        expect(ui.locator(".mq-title")).to_have_text("★ 皮卡丘")
        expect(ui.locator(".mq-left")).to_have_text("还剩 00:03:50")
        self.assertEqual(self.page.url, URL)
        self.assertEqual(self.js("window.clicks"), 0)
        self.js("""()=>{
          const key='gachamon-save-v1',s=JSON.parse(localStorage.getItem(key));
          s.money=300;localStorage.setItem(key,JSON.stringify(s));
        }""")
        self.away_tick(14)
        self.assertIsNone(self.js("localStorage.getItem('mq:away:result:v1')"))
        self.away_tick(15)
        self.away_tick(17)
        self.assertEqual(self.js("jobs.length"), 3)
        self.page.locator(".ti-go").click()
        expect(ui).to_contain_text("已停止")
        self.assertTrue(self.js("jobs[2].cancelled"))
        self.js("jobs[2].finish()")
        self.away_tick(25)
        self.assertEqual(self.js("jobs.length"), 3)
        self.assertIsNone(self.js("localStorage.getItem('mq:away:result:v1')"))

    def test_title_waits_only_for_running_game(self):
        ui = self.setup_away()
        other = self.context.new_page()
        other.route("**/*", lambda r: r.fulfill(content_type="text/html", body='<body><main id="screen-map" class="active"></main></body>'))
        other.goto(URL)
        other.add_script_tag(content=SCRIPT)
        locks = "async()=> (await navigator.locks.query()).held.filter(x=>x.name==='mq:active-game:316').length"
        self.assertEqual(self.js(locks), 1)
        ui.get_by_role("button", name="开始预测").click()
        expect(ui).to_contain_text("请关闭其他正在运行的游戏页面")
        self.away_tick(5)
        self.assertFalse(self.js("!!window.jobs"))
        other.evaluate(self.TITLE)
        other.wait_for_function("async()=>!(await navigator.locks.query()).held.some(x=>x.name==='mq:active-game:316')")
        self.away_tick(6)
        self.away_tick(7)
        self.away_tick(9)
        self.assertEqual(self.js("jobs.length"), 1)
        other.locator(".ti-go").click()
        self.assertEqual(self.js(locks), 1)
        self.js("jobs[0].finish()")
        expect(ui).to_contain_text("请关闭其他正在运行的游戏页面")
        other.close()
        ui.get_by_role("button", name="停止预测").click()
        self.away_tick(15)
        self.assertEqual(self.js("jobs.length"), 1)
        self.assertTrue(self.js("localStorage.getItem('gachamon-save-v1')===initialSave"))

    def test_running_game_returns_to_title_once(self):
        ui = self.setup_away("running")
        ui.get_by_label("预测时长").select_option("120")
        ui.get_by_label("停止条件").select_option("legend")
        self.page.add_init_script(script=self.AWAY_SCRIPT)
        self.js("""()=>{
          window.addEventListener('beforeunload',()=>{
            const s=JSON.parse(initialSave);s.lastTick+=2000;
            localStorage.setItem('gachamon-save-v1',JSON.stringify(s));
          });
        }""")
        with self.page.expect_navigation():
            ui.get_by_role("button", name="开始预测").click()
        self.assertEqual(self.page.url, URL)
        expect(ui).to_be_visible()
        self.assertFalse(self.js("!!window.jobs"))
        self.js(self.TITLE)
        expect(ui.locator(".mq-badge")).to_have_text("确认中")
        self.away_tick(1)
        self.away_tick(3)
        self.assertTrue(self.js("""()=>jobs[0].tick===Date.UTC(2026,11,28,10,0,2)&&
          jobs[0].opts.minutes===120&&jobs[0].opts.mode==='legend'&&window.clicks===0"""))
        self.js("jobs[0].finish()")
        expect(ui.locator(".mq-title")).to_have_text("★ 皮卡丘")
        self.page.reload()
        self.js(self.TITLE)
        expect(self.page.locator('[data-mega-version]')).to_have_attribute('data-mega-collapsed','true')
        self.assertIsNone(self.js("sessionStorage.getItem('mq:away:pending:v1')"))
        self.assertFalse(self.js("!!window.jobs"))

    def test_unknown_state_uses_independent_prediction(self):
        ui = self.setup_away("unknown")
        with self.page.expect_navigation():
            ui.get_by_role("button", name="开始预测").click()
        self.assertTrue(self.page.url.startswith(URL+"privacy#mq-away=solo&"))
        self.assertIsNone(self.js("sessionStorage.getItem('mq:away:pending:v1')"))

    def test_title_restarts_after_stored_result_and_does_not_enter(self):
        self.page.set_viewport_size({"width": 375, "height": 720})
        ui = self.setup_away()
        ui.get_by_role("button", name="开始预测").click()
        expect(ui.locator(".mq-badge")).to_have_text("确认中")
        self.away_tick(1)
        self.away_tick(3)
        self.js("jobs[0].finish()")
        self.page.get_by_label("收回悬浮条").click()
        bar = self.page.locator("[data-mega-version] > button:last-child")
        expect(bar).to_contain_text("★ 皮卡丘")
        self.page.reload()
        self.js(self.TITLE)
        self.page.add_script_tag(content=self.AWAY_SCRIPT)
        expect(bar).to_contain_text("★ 皮卡丘")
        bar.click()
        expect(ui.locator(".mq-badge")).to_have_text("上次离线预测")
        ui.get_by_role("button", name="开始预测").click()
        expect(ui.locator(".mq-badge")).to_have_text("确认中")
        self.away_tick(4)
        self.away_tick(6)
        self.js("jobs[0].finish()")
        expect(ui.locator(".mq-title")).to_be_visible()
        self.page.clock.set_fixed_time(datetime(2026, 12, 28, 10, 5, tzinfo=timezone.utc))
        expect(ui.locator(".mq-left")).to_have_text("已到建议上线时间")
        self.assertEqual(self.js("window.clicks"), 0)
        self.assertEqual(self.page.url, URL)

    def test_missing_web_locks_uses_independent_prediction(self):
        self.js("Object.defineProperty(navigator,'locks',{value:undefined})")
        ui = self.setup_away()
        with self.page.expect_navigation():
            ui.get_by_role("button", name="开始预测").click()
        self.assertTrue(self.page.url.startswith(URL+"privacy#mq-away=solo&"))

    def predict_away(self, label="内置 0.6.351"):
        # Use the real standalone page and selection handler with deterministic worker output.
        self.page.goto(URL + "privacy#mq-away=solo&app=/bundle/app.a01ad7ce1a.js")
        self.js("""label=>{
          const tick=Date.UTC(2026,11,28,10);
          const save={trainer:{id:2,since:100},lastTick:tick,mons:[{uid:'x',id:6,level:100}],team:['x']};
          localStorage.setItem('gachamon-save-v1',JSON.stringify(save));
          window.testResult={kind:'result',engine:'app.a01ad7ce1a.js',label,value:{tick,at:900000,span:900000,
            until:tick+540000,battles:10,captures:1,steps:10,money:100,items:0,ordinary:[],
            events:[{id:25,shiny:true,at:60000},{id:70061,gem:true,key:'charizardite-x',match:true,at:300000}]}};
        }""", label)
        marker = "function runUGJob(kind,save,opts,update){"
        self.page.add_script_tag(content=SCRIPT.replace(marker, marker + """
          if(kind==='offline'){const t=setTimeout(()=>update(window.testResult),0);return ()=>clearTimeout(t);}
        """))
        expect(self.page.locator(".mq-badge")).to_have_text("确认中")
        self.page.clock.set_fixed_time(datetime(2026, 12, 28, 10, 0, 10, tzinfo=timezone.utc))
        expect(self.page.locator(".mq-event")).to_have_count(2)

    def test_home_offline_countdown_and_selection(self):
        self.predict_away()
        expect(self.page.locator(".mq-left")).to_have_text("还剩 00:07:50")
        self.page.locator(".mq-event").first.click()
        expect(self.page.locator(".mq-left")).to_have_text("还剩 00:03:50")
        self.page.get_by_text("返回游戏", exact=True).click()
        self.page.wait_for_url(URL)
        self.load()
        panel = self.page.locator("[data-mega-version]")
        bar = panel.locator(":scope > :last-child")
        expect(bar).to_contain_text("路闪")
        self.js(self.TITLE)
        expect(bar).to_have_text("★ 皮卡丘 · 00:03:50 后可上线")
        self.page.clock.set_fixed_time(datetime(2026, 12, 28, 10, 0, 11, tzinfo=timezone.utc))
        expect(bar).to_have_text("★ 皮卡丘 · 00:03:49 后可上线")
        bar.click()
        expect(panel.get_by_role("tab", name="离线预测")).to_have_attribute("aria-selected", "true")
        expect(panel.locator(".mq-title")).to_have_text("★ 皮卡丘")
        expect(panel.locator(".mq-left")).to_have_text("还剩 00:03:49")
        panel.locator(".mq-event").last.click()
        panel.get_by_label("收回悬浮条").click()
        expect(bar).to_have_text("喷火龙 X 进化石 · 00:07:49 后可上线")
        self.page.reload()
        self.js(self.TITLE)
        self.load()
        expect(bar).to_have_text("喷火龙 X 进化石 · 00:07:49 后可上线")
        self.page.clock.set_fixed_time(datetime(2026, 12, 28, 10, 8, tzinfo=timezone.utc))
        expect(bar).to_have_text("喷火龙 X 进化石 · 可上线")
        bar.click()
        expect(panel.locator(".mq-left")).to_have_text("已到建议上线时间")
        panel.get_by_label("收回悬浮条").click()
        self.page.locator(".ti-go").click()
        expect(bar).to_contain_text("路闪")
        bar.click()
        expect(panel.get_by_role("tab", name="Mega 石")).to_have_attribute("aria-selected", "true")
        self.assertEqual(self.js("mq.readSave().lastTick"), self.js("now"))

    def test_home_ignores_stale_offline_forecast(self):
        self.predict_away()
        self.page.goto(URL)
        self.js(self.TITLE)
        self.load()
        bar = self.page.locator("[data-mega-version] > button:last-child")
        expect(bar).to_contain_text("喷火龙 X 进化石")
        original = self.js("localStorage.getItem(saveKey)")
        for change in ["s.trainer.id++", "s.lastTick++", "s.wildN=17", "s.mons[0].level--",
                       "s.adv={zone:{id:150}}"]:
            self.js("()=>{const s=JSON.parse(localStorage.getItem(saveKey));" + change + ";putSave(s)}")
            expect(bar).to_contain_text("路闪")
            self.js("raw=>localStorage.setItem(saveKey,raw)", original)
            expect(bar).to_contain_text("喷火龙 X 进化石")
        self.page.clock.set_fixed_time(datetime(2026, 12, 28, 10, 9, tzinfo=timezone.utc))
        expect(bar).to_contain_text("路闪")

    def test_home_ignores_estimate(self):
        self.predict_away("内置 0.6.351 · 参考")
        expect(self.page.locator(".mq-clock")).to_be_hidden()
        expect(self.page.locator(".mq-left")).to_be_hidden()
        self.assertIsNone(self.js("localStorage.getItem('mq:away:result:v1')"))
        self.page.goto(URL)
        self.js(self.TITLE)
        self.load()
        expect(self.page.locator("[data-mega-version] > button:last-child")).to_contain_text("路闪")
        expect(self.open_panel().get_by_role("tab", name="Mega 石")).to_have_attribute("aria-selected", "true")

    def test_current_engine_required_for_countdown(self):
        # Both a historic engine and a preload point at the bundled version.
        # The actual title is using another version, and the worker falls back.
        ui = self.setup_away()
        self.js("""()=>{
          localStorage.setItem('mq:away:engine:v1','/bundle/app.a01ad7ce1a.js');
          document.head.insertAdjacentHTML('beforeend','<link rel="modulepreload" href="/bundle/app.a01ad7ce1a.js">');
          document.querySelector('script[src]').src='/bundle/app.abcdef1234.js';
        }""")
        ui.get_by_role("button", name="开始预测").click()
        self.away_tick(1)
        self.away_tick(3)
        self.js("jobs[0].finish()")
        expect(ui.locator(".mq-title")).to_have_text("★ 皮卡丘")
        expect(ui.locator(".mq-badge")).to_contain_text("参考")
        expect(ui.locator(".mq-clock")).to_be_hidden()
        self.assertIsNone(self.js("localStorage.getItem('mq:away:result:v1')"))
        self.page.get_by_label("收回悬浮条").click()
        expect(self.page.locator("[data-mega-version] > button:last-child")).to_contain_text("路闪")

    def test_title_engine_change_invalidates_result(self):
        ui = self.setup_away()
        self.js("localStorage.setItem('mq:away:engine:v1','/bundle/app.abcdef1234.js')")
        ui.get_by_role("button", name="开始预测").click()
        self.away_tick(1)
        self.away_tick(3)
        self.js("jobs[0].finish()")
        expect(ui.locator(".mq-left")).to_be_visible()
        self.js("document.querySelector('script[src]').src='/bundle/app.abcdef1234.js'")
        self.away_tick(4)
        expect(ui.locator(".mq-left")).to_be_hidden()
        self.assertIsNone(self.js("localStorage.getItem('mq:away:result:v1')"))
        self.away_tick(5)
        self.away_tick(7)
        self.assertEqual(self.js("jobs.length"), 2)

    def test_title_uses_current_job_even_if_other_tab_replaces_cache(self):
        ui = self.setup_away()
        ui.get_by_role("button", name="开始预测").click()
        self.away_tick(1)
        self.away_tick(3)
        self.js("jobs[0].finish()")
        expect(ui.locator(".mq-title")).to_have_text("★ 皮卡丘")
        self.js("""()=>{
          const key='mq:away:result:v1',data=JSON.parse(localStorage.getItem(key));
          data.r.events[0].at=1000;
          data.r.events[0].id=150;
          localStorage.setItem(key,JSON.stringify(data));
        }""")
        self.page.get_by_label("收回悬浮条").click()
        bar = self.page.locator("[data-mega-version] > button:last-child")
        expect(bar).to_have_text("★ 皮卡丘 · 00:03:57 后可上线")
        bar.click()
        expect(ui.locator(".mq-left")).to_have_text("还剩 00:03:57")
        self.assertEqual(self.js("jobs.length"), 1)

    def test_device_time_jump_does_not_announce_capture_early(self):
        ui = self.setup_away()
        self.js("localStorage.setItem('pokecatch.clock',Date.now())")
        ui.get_by_role("button", name="开始预测").click()
        self.away_tick(1)
        self.away_tick(3)
        self.js("jobs[0].finish()")
        self.js("localStorage.setItem('pokecatch.clock',Date.now()+2000)")
        self.page.clock.set_fixed_time(datetime(2026, 12, 28, 10, 5, tzinfo=timezone.utc))
        expect(ui.locator(".mq-left")).to_have_text("还剩 00:03:55")
        self.page.get_by_label("收回悬浮条").click()
        bar = self.page.locator("[data-mega-version] > button:last-child")
        expect(bar).to_have_text("★ 皮卡丘 · 00:03:55 后可上线")
        self.js("localStorage.setItem('pokecatch.clock',Date.now())")
        expect(bar).to_have_text("★ 皮卡丘 · 可上线")
        self.assertTrue(self.js("jobs.length===1 && clicks===0 && localStorage.getItem('gachamon-save-v1')===initialSave"))

    def test_cache_requires_version_and_save_stamp(self):
        self.predict_away()
        self.page.goto(URL)
        self.js(self.TITLE)
        self.js("""()=>{
          const key='mq:away:result:v1',data=JSON.parse(localStorage.getItem(key));
          window.result=data;
          localStorage.setItem(key,JSON.stringify({...data,source:'app.abcdef1234.js'}));
        }""")
        self.load()
        bar = self.page.locator("[data-mega-version] > button:last-child")
        expect(bar).to_contain_text("路闪")
        self.js("localStorage.setItem('mq:away:result:v1',JSON.stringify(window.result))")
        expect(bar).to_contain_text("喷火龙 X 进化石")
        self.js("""()=>{
          delete window.result.stamp;
          localStorage.setItem('mq:away:result:v1',JSON.stringify(window.result));
        }""")
        expect(bar).to_contain_text("路闪")

    def test_offline_capture_targets(self):
        # Generate the encounters with the game's own start functions. Only the
        # fixture supplies the daily/weekly schedule, with no cloud connection.
        self.load()
        cases = self.js("""async()=>{
          const base=await fixture(),out=[];
          for(const kind of ['legend','raid','weekly']){
            const save=await runJob('probe',base,{kind},`
              load(save,now);
              // Fix the NPC allies at save creation. The offline jobs keep the game RNG.
              let draw=0;env.setRandom(()=>G.fixedRoll("fixture",draw++));
              A.buildChapter(32,true);G.healTeam();
              const s=G.S,R=ns.Raids,M=ns.MegaRaid;
              s.adv.speed=4;
              s.mons=[248,491,717,150,483,249].map((id,i)=>({
                ...G.makeMon(id,100,{shiny:true}),rank:5,uid:'m'+i,reg:'kanto'
              }));
              s.team=['m0','m1','m2'];s.road=s.team.slice();G.healTeam();
              if(opts.kind==='weekly'){
                snapshotTime=now+86400000;
                ns.Cloud={megaRaid:{week:async()=>({data:{week:M.weekKey(snapshotTime),boss:71501}})}};
                await M.loadWeek();ns.Cloud=undefined;
              }
              s.lastTick=snapshotTime+1;s.items["master-ball"]=1;
              s.buffs.capture={key:'golden-razz-berry',until:now+2*86400000};
              if(opts.kind==='raid'){
                ns.Cloud={raids:{days:async()=>({data:{today:R.dateKey(),days:{}}})}};
                await R.sync();ns.Cloud=undefined;
                s.eventTeams[R.teamKey('kanto')]=s.team.slice();
                if(!A.startRaid('kanto'))throw Error('Raid unavailable');
              }else if(!(opts.kind==='weekly'?A.startZone(71501,7):A.startZone(150))){
                throw Error('Zone unavailable');
              }
              return s;
            `);
            const weekly={week:'2026-12-29',boss:71501};
            const r=await runJob('offline',save,{minutes:15,mode:'legend',weekly});
            const hit=r.events.find(e=>e.match);
            out.push([r.tick-save.lastTick,r.target,hit?.id,hit?.at,!!hit?.shiny,r.until>r.tick]);
          }
          return out;
        }""")
        self.assertEqual(cases, [
            [0, 150, 150, 376320, False, False],
            [0, 52, 52, 327040, True, False],
            [0, 71501, None, None, False, True],
        ])

    def test_offline_completed_mega_raid(self):
        self.load()
        result = self.js("""async()=>{
          const s=await fixture();
          const both=await runJob('probe',s,{},`
            load(save,now);const M=ns.MegaChapters;
            for(let step=0;step<72;step++){
              snapshotTime=now+step*3600000;
              const raid=M.RAIDS.find(r=>!r.shiny&&M.active(r.key));
              if(!raid)continue;
              const key=raid.key;
              G.S.mega.g[key]=[1,0];G.S.mega.s[key]=[0,1];
              if(!A.startZone(M.zoneId(key)))throw Error('Raid unavailable');
              G.S.adv.zone.tries=2;G.S.lastTick=snapshotTime;
              return G.S;
            }
            throw Error('No chapter raid');
          `);
          const r=await runJob('offline',both,{minutes:15,mode:'full'});
          return [r.zoneGem,r.zoneFull,r.events.filter(e=>e.gem).length];
        }""")
        self.assertEqual(result, [True,True,0])

    def test_friend_deltas_reach_underground(self):
        self.js("""()=>{
          window.fetch=async()=>({ok:true,clone:()=>({json:async()=>window.reply})});
          localStorage.setItem('pokecatch-cloud-user',JSON.stringify({user:'me'}));
        }""")
        self.load()
        result = self.js("""async()=>{
          const s=await fixture();putSave(s);
          const friend=(uid,id)=>({uid,status:'accepted',name:uid+'#123',pts:1,
            team:[{id:25,level:80}],lend:[{id,u:'mon',level:100,rank:5}]});
          const a=friend('a',6),b=friend('b',9),c={...friend('c',3),lend:[]};
          const same=({uid})=>({status:'accepted',uid,same:true});
          const cache=friends=>localStorage.setItem('pokecatch-cloud-friends',
            JSON.stringify({user:'me',at:now,friends}));
          const read=()=>{mq.mqReadKept(s,true);return mq.mqFriendRoster(s).map(m=>[m.uid,m.id,m.fb])};
          const refresh=async(data,method='friends_list')=>{
            window.reply=data;
            await fetch('https://qglircqqrtgdvxawisoz.supabase.co/rest/v1/rpc/'+method);
            await Promise.resolve();
            return read();
          };
          cache([a,b,c]);
          const before=read();
          const allSame=await refresh([same(a),same(b),same(c)]);
          const changed=friend('b',3);
          const mixed=await refresh({list:[changed,{...same(a),pts:80},same(c)]},'friend_gift');
          const job=(kind,opts)=>new Promise((resolve,reject)=>mq.run(kind,s,opts,d=>{
            if(d.kind==='error')reject(Error(d.message));
            if(d.kind==='result')resolve(d.value);
          }));
          const plan=await job('plan',{depth:'mobile',goal:'reward'});
          const custom=await job('custom',{theme:'crystal',bay:0,from:1,team:['m0','m1','f:a:mon']});
          const loan=custom.team[2];
          const removed=await refresh({flist:[same(b),{...same(a),lend:[]}]},'cloud_sync');
          const withdrawn=await refresh([same(a)]);
          const empty=await refresh([]);
          return [before,allSame,mixed,plan.loanCount,[loan.id,loan.lent.name,loan.fb],removed,withdrawn,empty];
        }""")
        initial = [["f:a:mon", 6, 0.03], ["f:b:mon", 9, 0.03]]
        self.assertEqual(result, [initial, initial, [["f:a:mon", 6, 0.15], ["f:b:mon", 3, 0.03]],
                                   2, [6, "a", 0.15], [["f:b:mon", 3, 0.03]], [], []])

    def test_friend_cache_scope_and_recovery(self):
        self.js("window.fetch=async()=>({ok:true,clone:()=>({json:async()=>window.reply})})")
        self.load()
        result = self.js("""async()=>{
          const s=await fixture();putSave(s);
          const a={uid:'a',status:'accepted',lend:[{id:6,u:'one',level:100}]};
          const user=id=>localStorage.setItem('pokecatch-cloud-user',JSON.stringify({user:id}));
          const cache=(at,friends)=>localStorage.setItem('pokecatch-cloud-friends',
            JSON.stringify({user:'me',at,friends}));
          const read=()=>{mq.mqReadKept(s,true);return mq.mqFriends(s)?.flatMap(f=>f.lend.map(m=>m.id))??null};
          const delta=async()=>{
            window.reply=[{uid:'a',status:'accepted',same:true}];
            await fetch('https://qglircqqrtgdvxawisoz.supabase.co/rest/v1/rpc/friends_list');
            await Promise.resolve();
            return read();
          };
          user('me');cache(now-86400001,[a]);
          const expired=await delta();
          cache(now-12*3600000,[a]);
          const stale=read(),restored=await delta();
          user('other');
          const switched=read(),unmatched=await delta();
          user('me');cache(now,[{...a,lend:[{id:9,u:'two',level:100}]}]);
          return [expired,stale,restored,switched,unmatched,read()];
        }""")
        self.assertEqual(result, [None, None, [6], None, None, [9]])

    def test_loan_candidates_match_underground_rules(self):
        self.load()
        result = self.js("""async()=>{
          const s=await fixture(),day=mq.ugDay(now);
          const friends=[[6,70061,150],[501,650,90025],[9,3,149],[45,46,47]].map((ids,i)=>({
            uid:'p'+i,status:'accepted',lend:ids.map(id=>({u:'m'+id,id,level:100}))
          }));
          localStorage.setItem('pokecatch-cloud-user',JSON.stringify({user:'me'}));
          localStorage.setItem('pokecatch-cloud-friends',JSON.stringify({user:'me',at:now,friends}));
          mq.mqReadKept(s,true);
          s.fl={day,used:{'f:p2:m9':1,'f:p3:x':1,'f:p3:y':1,'f:p3:z':1}};
          s.under.used={'f:p2:m3':1};
          s.under.slots=[{...trip(1),team:['m0','m1','f:p2:m149']}];
          const compare=async()=>{
            const pool=await runJob('probe',s,{friends:mq.mqFriends(s)},`
              load(save,now);loadLoans();return loanPool.map(m=>m.id).sort((a,b)=>a-b);
            `);
            const candidates=mq.mqFriendRoster(s).map(m=>m.id).sort((a,b)=>a-b);
            return [candidates,pool];
          };
          const complete=await compare();
          s.adv.unlocked=64;s.adv.badges=['Forêt'];
          const locked=await compare();
          s.adv.badges.push('Maître Sinnoh');
          const sinnoh=await compare();
          s.link={to:'sinnoh',side:'to',stash:{team:[]}};
          return [complete,locked,sinnoh,await compare()];
        }""")
        for candidates, pool in result:
            self.assertEqual(candidates, pool)
        self.assertEqual([x[0] for x in result], [[6, 501, 650, 70061, 90025], [], [6, 70061, 90025], []])

    def test_borrowed_mon_and_loot(self):
        self.load()
        result = self.js("""async()=>{
          const s=await fixture();
          const f={status:'accepted',uid:'f1',name:'Friend',pts:80,lend:[{id:6,level:100,rank:5,u:'u',shiny:true}]};
          const opts={theme:'crystal',bay:0,from:1,team:['m0','m1','f:f1:u']};
          const high=await runJob('custom',s,{...opts,friends:[f]});
          const low=await runJob('custom',s,{...opts,friends:[{...f,pts:0}]});
          return [high.team[2].fb,high.loot.geodes,low.loot.geodes,high.loot.candy,low.loot.candy];
        }""")
        self.assertEqual(result[0], 0.15)
        self.assertEqual(result[1], result[2])
        self.assertGreater(result[4], 0)
        self.assertAlmostEqual(result[3], result[4]*1.15)

    def test_world_boss_changes_drops(self):
        self.load()
        result = self.js("""async()=>{
          const s={trainer:{id:1,since:1},mons:[],adv:{badges:['Forêt','Maître Sinnoh','Maître Kalos']},under:{n:0}};
          const out=[];
          for(const live of [0,1]){
            const r=await runJob('inspect',{...s,wb:{live}});
            const d=r.radar.runs[0].rows[0].drops;
            out.push([d.reduce((a,x,i)=>a+(i%8===7?x:0),0),d.reduce((a,x,i)=>a+(i%8<5?x:0),0)]);
          }
          return out;
        }""")
        self.assertEqual(result, [[0,70],[7,72]])
