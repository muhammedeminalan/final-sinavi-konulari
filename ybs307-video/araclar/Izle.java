import com.sun.jdi.*; import com.sun.jdi.connect.*; import com.sun.jdi.event.*; import com.sun.jdi.request.*;
import java.io.*; import java.nio.charset.StandardCharsets; import java.util.*;
/** Main sinifini satir satir izler: her satirdan ONCE yerel degiskenler ve o ana kadarki cikti. */
public class Izle {
  static String esc(String s){ StringBuilder b=new StringBuilder("\""); for(char c:s.toCharArray()){ if(c=='"'||c=='\\') b.append('\\').append(c); else if(c<32) b.append(String.format("\\u%04x",(int)c)); else b.append(c);} return b.append('"').toString(); }
  static String deger(Value v){
    if(v==null) return "\"null\"";
    if(v instanceof StringReference s) return esc("\""+s.value()+"\"");
    if(v instanceof CharValue c) return esc("'"+c.value()+"'");
    if(v instanceof ArrayReference a){ List<String> l=new ArrayList<>(); for(Value x:a.getValues()) l.add(deger(x)); return "["+String.join(",",l)+"]"; }
    if(v instanceof PrimitiveValue) return esc(v.toString());
    ObjectReference o=(ObjectReference)v; List<String> l=new ArrayList<>();
    for(Field f:o.referenceType().allFields()) if(!f.isStatic()&&!o.referenceType().name().startsWith("java")){ Value x=o.getValue(f); if(x==null||x instanceof PrimitiveValue||x instanceof StringReference) l.add(f.name()+"="+(x==null?"null":x.toString())); }
    if(o.referenceType().name().equals("java.lang.StringBuffer")) try{ ArrayReference b=(ArrayReference)o.getValue(o.referenceType().fieldByName("value")); int n=((IntegerValue)o.getValue(o.referenceType().fieldByName("count"))).value(); StringBuilder t=new StringBuilder(); for(int i=0;i<n;i++) t.append((char)((ByteValue)b.getValue(i)).value()); return esc(t.toString()); }catch(Exception x){}
    String n=o.referenceType().name(); return esc(n.substring(n.lastIndexOf('.')+1)+(l.isEmpty()?"":"("+String.join(", ",l)+")"));
  }
  public static void main(String[] a) throws Exception {
    LaunchingConnector lc=Bootstrap.virtualMachineManager().defaultConnector();
    Map<String,Connector.Argument> ar=lc.defaultArguments();
    ar.get("main").setValue("Main"); ar.get("options").setValue("-Dstdout.encoding=UTF-8 -Dstderr.encoding=UTF-8 -cp "+a[0]);
    VirtualMachine vm=lc.launch(ar); try(OutputStream gi=vm.process().getOutputStream()){ if(a.length>1) gi.write((a[1]+"\n").getBytes()); } InputStream in=vm.process().getInputStream(), er=vm.process().getErrorStream(); StepRequest[] tek=new StepRequest[1]; Set<ReferenceType> sinif=new LinkedHashSet<>(); ByteArrayOutputStream out=new ByteArrayOutputStream();
    EventRequestManager em=vm.eventRequestManager(); ClassPrepareRequest cp=em.createClassPrepareRequest(); for(String x:new String[]{"java.*","jdk.*","sun.*","com.*"}) cp.addClassExclusionFilter(x); cp.enable();
    PrintStream ps=new PrintStream(System.out,true,"UTF-8"); List<String> iz=new ArrayList<>(); boolean dev=true;
    while(dev){ EventSet es=vm.eventQueue().remove();
      for(Event e:es){
        if(e instanceof ClassPrepareEvent c){ sinif.add(c.referenceType()); if(c.referenceType().name().equals("Main")) for(String m:new String[]{"<clinit>","main"}) for(Method y:c.referenceType().methodsByName(m)) em.createBreakpointRequest(y.location()).enable(); }
        else if(e instanceof LocatableEvent s){
          if(e instanceof BreakpointEvent b){ if(tek[0]!=null){ if(!iz.isEmpty()&&b.location().method().name().equals("main")&&tek[0].isEnabled()&&iz.get(iz.size()-1).contains("\"metot\":\"main\"")) continue; } else { StepRequest r=tek[0]=em.createStepRequest(b.thread(),StepRequest.STEP_LINE,StepRequest.STEP_INTO); r.addClassExclusionFilter("java.*"); r.addClassExclusionFilter("jdk.*"); r.addClassExclusionFilter("sun.*"); r.addClassExclusionFilter("com.*"); r.enable(); } }
          StackFrame f=s.thread().frame(0); Thread.sleep(1); while(in.available()>0) out.write(in.readNBytes(in.available())); while(er.available()>0) out.write(er.readNBytes(er.available()));
          List<String> vs=new ArrayList<>(); try{ for(LocalVariable v:f.visibleVariables()) if(!v.name().equals("args")) vs.add(esc(v.name())+":"+deger(f.getValue(v))); }catch(AbsentInformationException x){}
          if(f.thisObject()!=null) for(Field g:f.thisObject().referenceType().allFields()) if(!g.isStatic()) vs.add(esc("this."+g.name())+":"+deger(f.thisObject().getValue(g)));
          for(ReferenceType t:sinif) for(Field g:t.fields()) if(g.isStatic()&&!g.isSynthetic()) vs.add(esc(t.name()+"."+g.name())+":"+deger(t.getValue(g)));
          iz.add("{\"satir\":"+s.location().lineNumber()+",\"metot\":"+esc(s.location().method().name())+",\"deg\":{"+String.join(",",vs)+"},\"cikti\":"+esc(out.toString(StandardCharsets.UTF_8))+"}");
        } else if(e instanceof VMDisconnectEvent){ dev=false; }
      }
      if(dev) es.resume(); }
    out.write(in.readAllBytes()); out.write(er.readAllBytes()); iz.add("{\"satir\":0,\"metot\":\"son\",\"deg\":{},\"cikti\":"+esc(out.toString(StandardCharsets.UTF_8))+"}");
    ps.println("[\n"+String.join(",\n",iz)+"\n]");
  }
}
