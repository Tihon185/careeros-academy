export type ApiClient = {
  request<T=any>(path:string, init?:RequestInit):Promise<T>;
  upload<T=any>(path:string,file:File):Promise<T>;
};

export function createApi(accessToken:string):ApiClient {
  async function request<T=any>(path:string,init:RequestInit={}):Promise<T>{
    const headers=new Headers(init.headers||{});
    headers.set('Authorization',`Bearer ${accessToken}`);
    if(init.body && !(init.body instanceof FormData)) headers.set('Content-Type','application/json');
    const response=await fetch(path,{...init,headers});
    const payload=await response.json().catch(()=>({detail:`HTTP ${response.status}`}));
    if(!response.ok){
      const message=typeof payload.detail==='string'?payload.detail:payload.detail?.message||`Request failed (${response.status})`;
      throw new Error(message);
    }
    return payload as T;
  }
  async function upload<T=any>(path:string,file:File):Promise<T>{
    const data=new FormData(); data.append('file',file);
    return request<T>(path,{method:'POST',body:data});
  }
  return {request,upload};
}
