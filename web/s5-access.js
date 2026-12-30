/* S5 UI helpers. No tokens, no cookies accessed, no role selector, no external return URL. */
function createAccess(){
  const roles=["head","education","research"];
  const uuid=/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;
  const roleOk=r=>roles.includes(r);
  const loginUrl=id=>"/auth/login"+(typeof id==="string"&&uuid.test(id)?"?run="+encodeURIComponent(id):"");
  function permissions(role,run){
    const authenticated=roleOk(role)&&(!run||role===run.my_role);
    const head=authenticated&&role==="head";
    return {authenticated,create:head&&!run,read:authenticated,manual:head&&!!run&&run.status==="open"&&run.manual.status==="pending",chat:head&&!!run&&run.plans_visible&&run.status==="open",recommend:authenticated&&!head&&run?.status==="open"&&run.plans_visible,approve:head&&run?.status==="open"&&run.plans_visible,logout:authenticated};
  }
  function accessMessage(status){return status===401?"login":status===403?"forbidden":status===503?"unavailable":"generic"}
  return {roleOk,loginUrl,permissions,accessMessage};
}
const DepartmentAccess=createAccess();
if(typeof module!=="undefined"&&module.exports)module.exports=DepartmentAccess;else globalThis.DepartmentAccess=DepartmentAccess;
