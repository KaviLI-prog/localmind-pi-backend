const CORS = {"Access-Control-Allow-Origin":"https://kavili-prog.github.io","Access-Control-Allow-Headers":"Content-Type","Access-Control-Allow-Methods":"GET,POST,OPTIONS"};
const J=(o,c=200)=>new Response(JSON.stringify(o),{status:c,headers:{"Content-Type":"application/json",...CORS}});
async function call(method,path,headers,body){
  const r=await fetch("https://api.minepi.com"+path,{method,headers:{"Content-Type":"application/json",...headers},body:body?JSON.stringify(body):undefined});
  let d={}; try{d=await r.json()}catch(e){}
  return [r.status,d];
}
export default async (req) => {
  const env = process.env;
  const u=new URL(req.url);
  if(req.method==="OPTIONS") return new Response("",{status:204,headers:CORS});
  if(u.pathname==="/api/health") return J({ok:true,app:"LocalMind",version:"pi-0.1.0",pi_api_key_configured:!!env.PI_API_KEY});
  if(u.pathname==="/validation-key.txt") return env.PI_VALIDATION_KEY?new Response(env.PI_VALIDATION_KEY,{headers:CORS}):new Response("",{status:404,headers:CORS});
  if(u.pathname==="/privacy") return new Response("<!doctype html><meta charset=utf-8><title>LocalMind Privacy</title><h1>LocalMind Privacy Policy</h1><p>Document checks run on your device. Pi sign-in is verified server-side via Pi Platform API; payments are approved/completed server-side. No data sold.</p>",{headers:{"Content-Type":"text/html",...CORS}});
  if(req.method==="POST"){
    let data={}; try{data=await req.json()}catch(e){}
    if(u.pathname==="/api/pi/auth"){
      if(!data.accessToken) return J({error:"accessToken required"},400);
      const [c,d]=await call("GET","/v2/me",{Authorization:"Bearer "+data.accessToken});
      return c===200?J({user:{uid:d.uid,username:d.username}}):J({error:"invalid Pi access token"},401);
    }
    if(u.pathname==="/api/pi/payments/approve"||u.pathname==="/api/pi/payments/complete"){
      if(!env.PI_API_KEY) return J({error:"PI_API_KEY not configured on server"},503);
      if(!data.paymentId) return J({error:"paymentId required"},400);
      const act=u.pathname.endsWith("approve")?"approve":"complete";
      if(act==="complete"&&!data.txid) return J({error:"paymentId and txid required"},400);
      const [c,d]=await call("POST",`/v2/payments/${data.paymentId}/${act}`,{Authorization:"Key "+env.PI_API_KEY},act==="complete"?{txid:data.txid}:{});
      return J(d,c);
    }
  }
  if(u.pathname==="/") return new Response("<!doctype html><meta charset=utf-8><title>LocalMind</title><h1>LocalMind backend</h1>",{headers:{"Content-Type":"text/html",...CORS}});
  return J({error:"not found"},404);
};
export const config = { path: ["/api/*", "/validation-key.txt", "/privacy", "/"] };
