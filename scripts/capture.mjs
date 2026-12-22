import { chromium } from 'playwright';
import fs from 'node:fs';
fs.mkdirSync('evidence',{recursive:true});
const browser=await chromium.launch({headless:true});
const context=await browser.newContext({viewport:{width:1600,height:1200},deviceScaleFactor:1});
const page=await context.newPage();
await page.goto('http://localhost:8000');
await page.getByRole('button',{name:'Convert value'}).click();
await page.getByText('25 → 77 F',{exact:true}).waitFor();
await page.screenshot({path:'evidence/application.png',fullPage:true});
const login=await context.request.post('http://localhost:3000/login',{data:{user:'admin',password:process.env.GRAFANA_ADMIN_PASSWORD}});
if(!login.ok())throw new Error('Grafana login failed: '+login.status());
for(const [uid,name] of [['converter','metrics'],['converter-logs','logs']]){
 await page.goto('http://localhost:3000/d/'+uid+'?orgId=1&from=now-5m&to=now&kiosk');
 await page.getByText(uid==='converter'?'Completed requests by HTTP status':'All application logs',{exact:false}).first().waitFor({timeout:60000});
 await page.waitForTimeout(12000);
 await page.screenshot({path:'evidence/'+name+'.png',fullPage:true});
}
await page.goto('http://localhost:9090/targets');
await page.waitForTimeout(3000);
await page.screenshot({path:'evidence/prometheus-target.png',fullPage:true});
await browser.close();
