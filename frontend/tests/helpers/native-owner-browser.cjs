// The Owner receives a native Edge window, never an attached automation session.
const assert=require('node:assert/strict');
const fs=require('node:fs'),net=require('node:net');
const {spawn}=require('node:child_process');

async function freePort(){
  return new Promise((resolve,reject)=>{
    const server=net.createServer();server.once('error',reject);
    server.listen(0,'127.0.0.1',()=>{const port=server.address().port;server.close(()=>resolve(port));});
  });
}

async function prepareNativeOwnerBrowser({chromium,edge,profile,prepare}){
  assert(!fs.existsSync(profile),'Use a fresh dedicated profile, never an Owner profile');
  fs.mkdirSync(profile);
  const debugPort=await freePort();
  const native=spawn(edge,[`--user-data-dir=${profile}`,'--remote-debugging-address=127.0.0.1',
    `--remote-debugging-port=${debugPort}`,'--no-first-run','--no-default-browser-check',
    '--window-size=1440,1000','about:blank'],{windowsHide:false,stdio:'ignore'});
  let connection;
  try{
    const endpoint=`http://127.0.0.1:${debugPort}`;
    const deadline=Date.now()+15000;
    let ready=false;
    while(Date.now()<deadline){
      assert.equal(native.exitCode,null,'Dedicated Edge exited before preparation');
      try{if((await fetch(endpoint+'/json/version')).ok){ready=true;break;}}catch{}
      await new Promise(resolve=>setTimeout(resolve,100));
    }
    assert(ready,'Dedicated Edge did not expose its preparation endpoint');
    connection=await chromium.connectOverCDP(endpoint);
    const context=connection.contexts()[0];
    const page=context.pages()[0]||await context.newPage();
    const result=await prepare({context,page});
    // Do not add a dialog listener that auto-accepts/dismisses Owner choices.
    // Disconnect the preparation connection so the browser itself owns dialogs.
    await connection.close();
    assert.equal(connection.isConnected(),false,'Never hand off an attached browser');
    assert.equal(native.exitCode,null,'Native browser must survive disconnection');
    return {native,result,pid:native.pid,debugPort,automationDisconnected:true};
  }catch(error){
    if(connection?.isConnected())await connection.close().catch(()=>{});
    // This is only the fresh synthetic preparation window, not an Owner window.
    if(native.exitCode===null)native.kill();
    throw error;
  }
}

module.exports={prepareNativeOwnerBrowser};
