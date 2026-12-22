import { chromium } from 'playwright';
import fs from 'node:fs';
fs.mkdirSync('evidence',{recursive:true});
const browser=await chromium.launch({headless:true});
const context=await browser.newContext({viewport:{width:1600,height:1200},deviceScaleFactor:1,locale:'en-US',timezoneId:'UTC'});
const page=await context.newPage();
page.on('pageerror',error=>console.log('BrowserError:',error.message));
page.on('console',message=>{if(message.type()==='error')console.log('BrowserConsole:',message.text().slice(0,1000));});
page.on('requestfailed',request=>console.log('RequestFailed:',request.url(),request.failure()?.errorText));
await page.goto('http://localhost:8000');
await page.getByRole('button',{name:'Convert value'}).click();
await page.getByText('25 → 77 F',{exact:true}).waitFor();
await page.locator('main').screenshot({path:'evidence/application.png'});
const login=await context.request.post('http://localhost:3000/login',{data:{user:'admin',password:process.env.GRAFANA_ADMIN_PASSWORD}});
if(!login.ok())throw new Error('Grafana login failed: '+login.status());
for(const [uid,name] of [['converter','metrics'],['converter-logs','logs']]){
 const response=await context.request.get('http://localhost:3000/api/dashboards/uid/'+uid);
 const dashboard=await response.json();
 if(!response.ok()) throw new Error('Dashboard API failed: '+response.status());
 const url=new URL(dashboard.meta.url,'http://localhost:3000');
 url.searchParams.set('orgId','1');url.searchParams.set('from','now-5m');url.searchParams.set('to','now');// Keep the dashboard title and student identity visible.
 console.log('Opening dashboard',url.toString());
 await page.goto(url.toString());
 try {
  await page.getByText(uid==='converter'?'Completed requests by HTTP status':'All application logs',{exact:false}).first().waitFor({timeout:45000});
 } catch(error) {
  await page.screenshot({path:'evidence/failure-'+uid+'.png',fullPage:true});
  fs.writeFileSync('evidence/failure-'+uid+'.txt',await page.locator('body').innerText());
  console.log('Dashboard page URL',page.url());
  console.log((await page.locator('body').innerText()).slice(0,6000));
  throw error;
 }
 await page.waitForTimeout(12000);
 await page.screenshot({path:'evidence/'+name+'.png',fullPage:true});
}
await page.goto('http://localhost:9090/targets');
await page.waitForTimeout(3000);
await page.screenshot({path:'evidence/prometheus-target.png',fullPage:true});
await browser.close();
