const assert = require("node:assert/strict");
const { execFileSync } = require("node:child_process");
const { chromium } = require("playwright-core");
(async () => {
  const browser = await chromium.launch({executablePath:process.env.CHROMIUM_PATH,headless:true,args:["--no-sandbox"]});
  try {
    const context = await browser.newContext({
      viewport:{width:360,height:780},deviceScaleFactor:2,isMobile:true,hasTouch:true,
      acceptDownloads:true,serviceWorkers:"block"
    });
    const page = await context.newPage(); page.setDefaultTimeout(8000);
    const origin = process.env.CLIP_ORIGIN;
    assert.match(origin,/^http:\/\/127\.0\.0\.1:\d+$/);
    const requests = [], unexpected = [];
    await page.route("**/*",route => {
      const url = route.request().url();
      if (new URL(url).origin !== origin) { unexpected.push("unexpected origin"); return route.abort(); }
      requests.push([route.request().method(),new URL(url).pathname]);
      return route.continue();
    });
    page.on("pageerror", error => unexpected.push(error.message));
    const start = await page.goto(origin);
    assert.equal(start.status(), 200);
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth),360);
    const button = page.getByRole("button",{name:"Render video"});
    const status = page.locator("#renderStatus");
    await button.tap();
    assert.match(await status.textContent(),/Choose a video file/);
    await page.locator("#videoFile").setInputFiles("fixture.mp4");
    await button.tap();
    assert.match(await status.textContent(),/Confirm you have the rights/);
    assert.equal(requests.filter(x=>x[0]==="POST").length,0);
    const label = "Olly's [%{pts}], £: TEST!";
    await page.locator("#pageName").fill(label);
    assert.equal(await page.locator("#watermarkPreview").textContent(),label);
    await page.locator("#rights").check();
    const post = page.waitForResponse(r => r.url().endsWith("/api/render"));
    await button.tap();
    const response = await post;
    assert.equal(response.status(),200,await response.text());
    const link = page.getByRole("link",{name:"Download your MP4"});
    await link.waitFor({state:"visible"});
    const download = page.waitForEvent("download");
    await link.tap();
    const file = await download;
    assert.equal(file.suggestedFilename(),"top-clips-export.mp4");
    await file.saveAs("downloaded.mp4");
    const info = JSON.parse(execFileSync("ffprobe",["-v","error","-show_entries","stream=codec_name,width,height,pix_fmt","-of","json","downloaded.mp4"],{encoding:"utf8"}));
    assert.ok(info.streams.some(x=>x.codec_name==="h264"&&x.width===1080&&x.height===1920&&x.pix_fmt==="yuv420p"));
    assert.equal(requests.filter(x=>x[0]==="POST" && x[1]==="/api/render").length,1);
    assert.equal(await button.isEnabled(),true);
    assert.deepEqual(unexpected,[]);
    console.log("PASS: 360×780 touch viewport; missing file + rights guard; literal preview; real multipart upload; HTTP download; 1080×1920 H.264 yuv420p.");
  } finally { await browser.close(); }
})().catch(e=>{console.error(e.message);process.exitCode=1});
