const {chromium}=require('playwright'),assert=require('node:assert/strict'),path=require('node:path'),fs=require('node:fs'),{pathToFileURL}=require('node:url');
(async()=>{const b=await chromium.launch({headless:true,executablePath:process.env.ELYSIUM_TEST_BROWSER});try{
 const p=await b.newPage({viewport:{width:1280,height:720}});
 await p.goto(pathToFileURL(path.join(process.argv[2],'public/Elysium/Elysium.html')).href);
 const netflix=p.locator('#tiles a[aria-label="Netflix"] [data-ely-clear-face]');await netflix.waitFor();
 assert.equal(await netflix.locator('svg[data-ely-clear-brand=netflix]').count(),1);
 assert.equal(await netflix.locator('img').count(),0);
 const bg=await netflix.evaluate(e=>getComputedStyle(e).backgroundImage);
 assert.match(bg,/color-mix|rgba|color\(/);assert.notEqual(bg,'none');
 assert.equal(await p.locator('#tiles>a').count(),11);
 const am=p.locator('#tiles svg[data-ely-clear-brand=applemusic]'),pd=p.locator('#tiles svg[data-ely-clear-brand=pandora]');
 assert.equal(await am.locator('linearGradient').count(),2);assert.equal(await am.locator('path').count(),2);assert.equal(await am.locator('rect').count(),0);assert.ok(await am.locator('[id$=graphite]').count());
 assert.equal(await pd.locator('linearGradient').count(),1);assert.equal(await pd.locator('clipPath').count(),1);
 for(const mark of [am,pd])assert.ok(await mark.evaluate(svg=>Array.from(svg.querySelectorAll('[fill^="url("], [clip-path^="url("]')).every(e=>[e.getAttribute('fill'),e.getAttribute('clip-path')].filter(v=>v?.startsWith('url(')).every(v=>svg.querySelector('#'+v.slice(5,-1))!==null))));

 await p.locator('#play').click();
 assert.equal(await p.locator('#games a[aria-label="Xbox"] svg[data-ely-clear-brand=xbox]').count(),1);
 assert.equal(await p.locator('#games a[aria-label="Flashpoint"] svg[data-ely-clear-brand=flashpoint]').count(),1);
 assert.equal(await p.locator('#games>a').count(),10);
 // A synthetic legacy private grid represents the actual old direct-image
 // markup and delayed Play asset replacement, without copying private data.
 const q=await b.newPage();
 await q.setContent('<body data-texture37="dark-aero"><dialog id="adminSettings"></dialog><main><section id="tiles"><a href="https://www.netflix.com/browse"><img alt="" src="data:image/gif;base64,R0lGODlhAQABAIAAAAAAAP///yH5BAEAAAAALAAAAAABAAEAAAIBRAA7">Netflix</a><a data-custom="1" href="https://www.youtube.com/tv"><img alt="" src="data:image/gif;base64,R0lGODlhAQABAIAAAAAAAP///yH5BAEAAAAALAAAAAABAAEAAAIBRAA7">Custom</a></section><section id="games"><a href="elysium://ps5"><div class="symbol"><img alt=""></div>PlayStation 5</a><a href="elysium://dolphin"><div class="symbol"><img alt=""></div>Dolphin</a></section></main></body>');
 const src=fs.readFileSync(path.join(__dirname,'../Elysium/glance-palette.js'),'utf8').split('// One clear glass face, independent of the source artwork.')[1];
 await q.addScriptTag({content:'// One clear glass face, independent of the source artwork.'+src});
 await q.locator('#tiles svg[data-ely-clear-brand=netflix]').waitFor({state:'attached'});
 assert.equal(await q.locator('#tiles a[data-custom] img').count(),1);
 assert.equal(await q.locator('#games a[href="elysium://dolphin"] img').count(),1);
 assert.equal(await q.locator('#games svg[data-ely-clear-brand=ps5]').count(),1);
 await q.evaluate(()=>{document.querySelector('#games a[href="elysium://ps5"] .symbol').replaceChildren(new Image())});
 await q.locator('#games svg[data-ely-clear-brand=ps5]').waitFor({state:'attached'});
 assert.equal(await q.locator('#games a[href="elysium://ps5"] img').count(),0);
 console.log('PASS clear Aero marks for public tiles and legacy private images, custom art and transparent emblems preserved');
 }finally{await b.close()}})().catch(e=>{console.error(e);process.exit(1)});
