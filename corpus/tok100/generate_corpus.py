#!/usr/bin/env python3
"""Generate 100 deterministic Tok programs + independently computed expected stdout.
For tok2humble cross-check: Humble translation must reproduce expected/ exactly.
No file/env/argv/time/random input anywhere: pure stdout programs only.
"""
import json, pathlib
ROOT = pathlib.Path(__file__).parent
PROGS = []
def add(slug, cat, code, expected):
    if not expected.endswith("\n"): expected += "\n"
    PROGS.append(dict(slug=slug, category=cat, code=code.strip()+"\n", expected=expected))
def main(slug, cat, body, expected, pre=""):
    add(slug, cat, (pre+"\n" if pre else "")+"fn main() !io {\n"+body.strip()+"\n}", expected)

# ---- 001-010 arithmetic ----
main("add-mul-precedence","arithmetic",'print(2+3*4); print(" "); print((2+3)*4); print("\\n")',"14 20")
main("div-mod-signs","arithmetic",'print((0-7)/2); print(" "); print((0-7)%2); print(" "); print(7%(0-2)); print("\\n")',"-3 -1 1")
main("wrap-overflow","arithmetic",'print(9223372036854775807+1); print("\\n")',"-9223372036854775808")
main("compound-assign","arithmetic",'x:=10\nx+=5; x*=3; x-=7; x/=2; x%=6\nprint(x); print("\\n")',str(((10+5)*3-7)//2%6))
main("negation-abs","arithmetic",'x:=0-42\nif x<0 { x=0-x }\nprint(x); print("\\n")',"42")
main("min-max-clamp","arithmetic",'x:=17\nif x>10 { x=10 }\nif x<0 { x=0 }\nprint(x); print("\\n")',"10")
main("digit-sum","arithmetic",'n:=9875; s:=0\nfor n>0 { s+=n%10; n/=10 }\nprint(s); print("\\n")',str(sum(map(int,"9875"))))
main("gcd-euclid","arithmetic",'a:=1071; b:=462\nfor b!=0 { t:=a%b; a=b; b=t }\nprint(a); print("\\n")',"21")
main("pow-loop","arithmetic",'r:=1\nfor i in 0..10 { r*=3 }\nprint(r); print("\\n")',str(3**10))
main("triangular","arithmetic",'s:=0\nfor i in 1..101 { s+=i }\nprint(s); print("\\n")',str(100*101//2))

# ---- 011-020 bitwise ----
main("bit-and-or-xor","bitwise",'print(12&10); print(" "); print(12|10); print(" "); print(12^10); print("\\n")',f"{12&10} {12|10} {12^10}")
main("shifts","bitwise",'print(1<<10); print(" "); print(1024>>3); print(" "); print((0-16)>>2); print("\\n")',"1024 128 -4")
main("bit-not-mask","bitwise",'print(~0); print(" "); print(255&15); print("\\n")',"-1 15")
main("popcount","bitwise",'n:=727; c:=0\nfor n!=0 { c+=n&1; n>>=1 }\nprint(c); print("\\n")',str(bin(0b1011010111).count("1")))
main("bit-test-set-clear","bitwise",'x:=0; x|=1<<5; x|=1<<2; x&=~(1<<2)\nprint(x); print(" "); print(x&(1<<5)!=0); print("\\n")',"32 true")
main("xor-swap","bitwise",'a:=17; b:=99; a^=b; b^=a; a^=b\nprint(a); print(" "); print(b); print("\\n")',"99 17")
main("hex-literals","bitwise",'print(0xff); print(" "); print(0x10+0x20); print("\\n")',"255 48")
main("rotate-ish","bitwise",'x:=0x81; r:=((x<<1)|(x>>7))&255\nprint(r); print("\\n")',str(((0x81<<1)|(0x81>>7))&255))
main("flag-combine","bitwise",'f:=1|4|16\nprint(f); print(" "); print(f&4!=0); print(" "); print(f&2!=0); print("\\n")',"21 true false")
main("shift-mask63","bitwise",'print(1<<65); print("\\n")',str(1<<1))  # count masked &63

# ---- 021-030 control ----
main("fizzbuzz-small","control",'for i in 1..16 {\n if i%15==0 { print("FizzBuzz\\n") } else if i%3==0 { print("Fizz\\n") } else if i%5==0 { print("Buzz\\n") } else { print(i); print("\\n") }\n}',
 "\n".join("FizzBuzz" if i%15==0 else "Fizz" if i%3==0 else "Buzz" if i%5==0 else str(i) for i in range(1,16)))
main("break-continue","control",'s:=0\nfor i in 0..20 { if i%2==0 { continue } if i>13 { break } s+=i }\nprint(s); print("\\n")',str(sum(i for i in range(20) if i%2 and i<=13)))
main("nested-loops-grid","control",'for r in 0..3 { for c in 0..4 { print(r*4+c); print(" ") } print("\\n") }',
 "\n".join(" ".join(str(r*4+c) for c in range(4))+" " for r in range(3)))
main("while-countdown","control",'n:=5\nfor n>0 { print(n); print(" "); n-=1 }\nprint("go\\n")',"5 4 3 2 1 go")
main("collatz-steps","control",'n:=27; steps:=0\nfor n!=1 { if n%2==0 { n/=2 } else { n=n*3+1 } steps+=1 }\nprint(steps); print("\\n")',"111")
main("prime-count","control",'count:=0\nfor n in 2..50 { prime:=true; d:=2; for d*d<=n { if n%d==0 { prime=false } d+=1 } if prime { count+=1 } }\nprint(count); print("\\n")',"15")
main("bool-logic","control",'print(1<2 && 3>2); print(" "); print(1>2 || 3>2); print(" "); print(!(1==1)); print("\\n")',"true true false")
main("else-if-chain","control",'score:=83\nif score>=90 { print("A\\n") } else if score>=80 { print("B\\n") } else if score>=70 { print("C\\n") } else { print("F\\n") }',"B")
main("range-empty","control",'c:=0\nfor i in 5..5 { c+=1 }\nprint(c); print("\\n")',"0")
main("sieve-count","control",'xs:=alloc(i64,31)\nfor i in 2..31 { if xs[i]==0 { for j in i*i..31 { if j%i==0 { xs[j]=1 } } } }\nc:=0\nfor i in 2..31 { if xs[i]==0 { c+=1 } }\nprint(c); print("\\n")',"10")

# ---- 031-040 functions/recursion ----
add("fib-recursion","functions",'fn fib(n:i64)->i64{ if n<2 {ret n} ret fib(n-1)+fib(n-2) }\nfn main() !io { print(fib(20)); print("\\n") }',"6765")
add("factorial","functions",'fn fact(n:i64)->i64{ if n<=1 {ret 1} ret n*fact(n-1) }\nfn main() !io { print(fact(12)); print("\\n") }',str(479001600))
add("mutual-even-odd","functions",'fn even(n:i64)->bool{ if n==0 {ret true} ret odd(n-1) }\nfn odd(n:i64)->bool{ if n==0 {ret false} ret even(n-1) }\nfn main() !io { print(even(100)); print(" "); print(odd(100)); print("\\n") }',"true false")
add("ackermann-small","functions",'fn ack(m:i64,n:i64)->i64{ if m==0 {ret n+1} if n==0 {ret ack(m-1,1)} ret ack(m-1,ack(m,n-1)) }\nfn main() !io { print(ack(2,3)); print("\\n") }',"9")
add("multi-return-early","functions",'fn sign(x:i64)->i64{ if x<0 {ret 0-1} if x>0 {ret 1} ret 0 }\nfn main() !io { print(sign(0-9)); print(" "); print(sign(0)); print(" "); print(sign(9)); print("\\n") }',"-1 0 1")
add("fn-calls-fn","functions",'fn sq(x:i64)->i64{ret x*x}\nfn sumsq(a:i64,b:i64)->i64{ret sq(a)+sq(b)}\nfn main() !io { print(sumsq(3,4)); print("\\n") }',"25")
add("global-counter","functions",'count:=0\nfn bump(){ count+=1 }\nfn main() !io { bump(); bump(); bump(); print(count); print("\\n") }',"3")
add("shadow-local","functions",'x:=1\nfn main() !io { x:=2; print(x); print("\\n") }',"2")
add("deep-recursion-sum","functions",'fn sumto(n:i64)->i64{ if n==0 {ret 0} ret n+sumto(n-1) }\nfn main() !io { print(sumto(500)); print("\\n") }',str(500*501//2))
add("hanoi-moves","functions",'fn hanoi(n:i64)->i64{ if n==0 {ret 0} ret 2*hanoi(n-1)+1 }\nfn main() !io { print(hanoi(10)); print("\\n") }',str(2**10-1))

# ---- 041-050 slices ----
main("slice-sum-len","slices",'xs:=[10,20,12]\ns:=0\nfor x in xs { s+=x }\nprint(s); print(" "); print(len(xs)); print("\\n")',"42 3")
main("slice-max-min","slices",'xs:=[7,2,19,4,19,1]\nhi:=xs[0]; lo:=xs[0]\nfor x in xs { if x>hi {hi=x} if x<lo {lo=x} }\nprint(hi); print(" "); print(lo); print("\\n")',"19 1")
main("slice-reverse-inplace","slices",'xs:=[1,2,3,4,5]\nfor i in 0..len(xs)/2 { t:=xs[i]; xs[i]=xs[len(xs)-1-i]; xs[len(xs)-1-i]=t }\nfor x in xs { print(x); print(" ") }\nprint("\\n")',"5 4 3 2 1 ")
main("bubble-sort","slices",'xs:=[5,2,9,1,7,3]\nfor i in 0..len(xs) { for j in 0..len(xs)-1-i { if xs[j]>xs[j+1] { t:=xs[j]; xs[j]=xs[j+1]; xs[j+1]=t } } }\nfor x in xs { print(x); print(" ") }\nprint("\\n")',"1 2 3 5 7 9 ")
main("binary-search","slices",'xs:=[2,5,8,12,16,23,38,56,72,91]\nlo:=0; hi:=len(xs)-1; found:=0-1\nfor lo<=hi { mid:=(lo+hi)/2; if xs[mid]==23 { found=mid; lo=hi+1 } else if xs[mid]<23 { lo=mid+1 } else { hi=mid-1 } }\nprint(found); print("\\n")',"5")
main("alloc-fill-squares","slices",'xs:=alloc(i64,6)\nfor i in 0..len(xs) { xs[i]=i*i }\nfor x in xs { print(x); print(" ") }\nprint("\\n")',"0 1 4 9 16 25 ")
main("slice-equality","slices",'print([1,2,3]==[1,2,3]); print(" "); print([1,2]==[1,3]); print("\\n")',"true false")
main("empty-slice","slices",'xs:=alloc(i64,0)\nprint(len(xs)); print(" "); print(xs==[]); print("\\n")',"0 true")
main("dot-product","slices",'a:=[1,2,3,4]; b:=[5,6,7,8]; s:=0\nfor i in 0..len(a) { s+=a[i]*b[i] }\nprint(s); print("\\n")',str(1*5+2*6+3*7+4*8))
main("histogram","slices",'xs:=[1,2,2,3,3,3,1]\nh:=alloc(i64,4)\nfor x in xs { h[x]+=1 }\nfor i in 1..4 { print(h[i]); print(" ") }\nprint("\\n")',"2 2 3 ")

# ---- 051-060 strings ----
main("string-len-print","strings",'s:="assembly"\nprint(s); print(" "); print(len(s)); print("\\n")',"assembly 8")
main("count-vowels","strings",'s:="programming"; n:=0\nfor c in s { if c==\'a\'||c==\'e\'||c==\'i\'||c==\'o\'||c==\'u\' { n+=1 } }\nprint(n); print("\\n")',"3")
main("reverse-string","strings",'s:="tok"; r:=alloc(u8,len(s))\nfor i in 0..len(s) { r[i]=s[len(s)-1-i] }\nprint(r); print("\\n")',"kot")
main("substring","strings",'print(sub("hello world",6,11)); print("\\n")',"world")
main("string-equality","strings",'print("abc"=="abc"); print(" "); print("abc"=="abd"); print("\\n")',"true false")
main("caesar-shift","strings",'s:="abcxyz"; r:=alloc(u8,len(s))\nfor i in 0..len(s) { r[i]=u8(97+(i64(s[i])-97+3)%26) }\nprint(r); print("\\n")',"defabc")
main("nested-string-table","strings",'names:=["ada","grace","edsger"]\nbest:=names[0]\nfor s in names { if len(s)>len(best) { best=s } }\nprint(best); print(" "); print(len(names)); print("\\n")',"edsger 3")
main("ragged-matrix","strings",'m:=[[1,2],[3,4,5],[6]]; total:=0\nfor row in m { for v in row { total+=v } }\nprint(total); print("\\n")',"21")
main("byte-values","strings",'s:="Az"\nprint(i64(s[0])); print(" "); print(i64(s[1])); print("\\n")',"65 122")
main("count-char","strings",'s:="mississippi"; n:=0\nfor c in s { if c==\'s\' { n+=1 } }\nprint(n); print("\\n")',"4")

# ---- 061-070 structs/enums ----
add("struct-point","structs",'struct Point{x:i64,y:i64}\nfn main() !io { p:=Point{x:3,y:4}; print(p.x*p.x+p.y*p.y); print("\\n") }',"25")
add("struct-nested","structs",'struct Point{x:i64,y:i64}\nstruct Named{name:[]u8,at:Point}\nfn main() !io { h:=Named{name:"home",at:Point{x:3,y:4}}; print(h.name); print(" "); print(h.at.x+h.at.y); print("\\n") }',"home 7")
add("struct-mutate","structs",'struct Counter{n:i64}\nfn main() !io { c:=Counter{n:10}; c.n+=5; print(c.n); print("\\n") }',"15")
add("struct-slice-field","structs",'struct Bag{items:[]i64,label:[]u8}\nfn main() !io { b:=Bag{items:[1,2,3],label:"bag"}; print(len(b.items)); print(" "); print(b.label); print("\\n") }',"3 bag")
add("enum-match-area","structs",'struct Point{x:i64,y:i64}\nenum Shape{Circle(i64),Rect(Point),Empty}\nfn area(s:Shape)->i64{ ret match s { Circle(r)=>r*r, Rect(p)=>p.x*p.y, Empty=>0 } }\nfn main() !io { print(area(Shape.Circle(3))); print(" "); print(area(Shape.Rect(Point{x:3,y:4}))); print(" "); print(area(Shape.Empty)); print("\\n") }',"9 12 0")
add("enum-alloc-array","structs",'enum Shape{Circle(i64),Empty}\nfn area(s:Shape)->i64{ ret match s { Circle(r)=>r*r, Empty=>0 } }\nfn main() !io { xs:=alloc(Shape,3); xs[0]=Shape.Circle(2); xs[1]=Shape.Empty; xs[2]=Shape.Circle(5); t:=0; for s in xs { t+=area(s) } print(t); print("\\n") }',"29")
add("struct-invariant-promise","structs",'struct Ledger{supply:i64,a:i64,b:i64, invariant supply==a+b && a>=0 && b>=0}\nfn move(l:Ledger,amt:i64)->Ledger promise amt>=0 && amt<=l.a ensures ret.supply==l.supply { ret Ledger{supply:l.supply,a:l.a-amt,b:l.b+amt} }\nfn main() !io { l:=move(Ledger{supply:100,a:70,b:30},25); print(l.a); print(" "); print(l.b); print(" "); print(l.supply); print("\\n") }',"45 55 100")
add("struct-value-copy","structs",'struct P{x:i64}\nfn main() !io { a:=P{x:1}; b:=a; b.x=99; print(a.x); print(" "); print(b.x); print("\\n") }',"1 99")
add("enum-result-like","structs",'enum Opt{Some(i64),None}\nfn get(o:Opt)->i64{ ret match o { Some(v)=>v, None=>0-1 } }\nfn main() !io { print(get(Opt.Some(7))); print(" "); print(get(Opt.None)); print("\\n") }',"7 -1")
add("struct-list-sum","structs",'struct Item{price:i64,qty:i64}\nfn main() !io { xs:=[Item{price:10,qty:2},Item{price:5,qty:3}]; t:=0; for it in xs { t+=it.price*it.qty } print(t); print("\\n") }',"35")

# ---- 071-080 errors/closures ----
add("error-div-ok-err","errors",'fn div(a:i64,b:i64)->!i64{ if b==0 {ret err(1)} ret ok(a/b) }\nfn main() !io { print(match div(20,4){Ok(v)=>v,Err(e)=>0-e}); print(" "); print(match div(1,0){Ok(v)=>v,Err(e)=>e}); print("\\n") }',"5 1")
add("error-propagate","errors",'fn div(a:i64,b:i64)->!i64{ if b==0 {ret err(1)} ret ok(a/b) }\nfn calc()->!i64{ x:=div(20,2)?; y:=div(x,5)?; ret ok(y+100) }\nfn main() !io { print(match calc(){Ok(v)=>v,Err(e)=>0-e}); print("\\n") }',"102")
add("error-propagate-fail","errors",'fn div(a:i64,b:i64)->!i64{ if b==0 {ret err(7)} ret ok(a/b) }\nfn calc()->!i64{ x:=div(20,0)?; ret ok(x+1) }\nfn main() !io { print(match calc(){Ok(v)=>v,Err(e)=>e}); print("\\n") }',"7")
add("closure-map-square","closures",'fn map(xs:[]i64,cb:fn(i64)->i64)->[]i64{ out:=alloc(i64,len(xs)); for i in 0..len(xs){out[i]=cb(xs[i])} ret out }\nfn main() !io { ys:=map([1,2,3,4],fn(x){ret x*x}); print(ys[3]); print("\\n") }',"16")
add("closure-capture","closures",'fn make_adder(k:i64)->fn(i64)->i64{ ret fn(x:i64)->i64{ret x+k} }\nfn main() !io { add3:=make_adder(3); add100:=make_adder(100); print(add3(10)); print(" "); print(add100(10)); print("\\n") }',"13 110")
add("closure-handler-array","closures",'fn make_adder(k:i64)->fn(i64)->i64{ ret fn(x:i64)->i64{ret x+k} }\nfn main() !io { hs:=[make_adder(3),make_adder(100),fn(x:i64)->i64{ret x*10}]; t:=0; for h in hs { t+=h(1) } print(t); print("\\n") }',str(4+101+10))
add("fn-value-top-level","closures",'fn twice(x:i64)->i64{ret x*2}\nfn apply(f:fn(i64)->i64,x:i64)->i64{ret f(x)}\nfn main() !io { print(apply(twice,21)); print("\\n") }',"42")
add("closure-shared-slice","closures",'fn main() !io { clicks:=alloc(i64,1); inc:=fn(n:i64) !io { clicks[0]+=n }; inc(1); inc(2); print(clicks[0]); print("\\n") }',"3")
add("error-parse-digit","errors",'fn digit(c:u8)->!i64{ if c<\'0\'||c>\'9\' {ret err(2)} ret ok(i64(c)-48) }\nfn main() !io { print(match digit(\'7\'){Ok(v)=>v,Err(e)=>0-e}); print(" "); print(match digit(\'x\'){Ok(v)=>v,Err(e)=>e}); print("\\n") }',"7 2")
add("bool-slice-compare","errors",'print([1,2]==[1,2]); print(" "); print("tok"=="tok"); print("\\n")',"true true") if False else None
# fix 080 as a main program (add above was guarded out)
main("bool-slice-compare","errors",'print([1,2]==[1,2]); print(" "); print("tok"=="tok"); print("\\n")',"true true")

# ---- 081-090 floats ----
main("float-add-print","floats",'print(1.5+2.25); print(" "); print(0.1+0.2); print("\\n")',"3.75 0.3")
main("float-div","floats",'print(10.0/3.0); print(" "); print(f64(7)/2); print("\\n")',"3.333333 3.5")
main("float-area","floats",'r:=2.0\nprint(3.141592653589793*r*r); print("\\n")',"12.566371")
main("float-conversions","floats",'print(i64(9.99)); print(" "); print(i64(0.0-9.99)); print(" "); print(f64(7)); print("\\n")',"9 -9 7.0")
main("float-sqrt-floor","floats",'print(sqrt(2.0)); print(" "); print(floor(0.0-1.5)); print(" "); print(ceil(1.1)); print("\\n")',"1.414214 -2.0 2.0")
main("float-round-fmin-fmax","floats",'print(round(2.5)); print(" "); print(round(3.5)); print(" "); print(fmin(1.0,2.0)); print(" "); print(fmax(1.0,2.0)); print("\\n")',"2.0 4.0 1.0 2.0")
main("float-slice-sum","floats",'xs:=[1.5,2.5,3.0]; s:=0.0\nfor x in xs { s+=x }\nprint(s); print("\\n")',"7.0")
main("float-inf-negzero","floats",'print(1.0/0.0); print(" "); print(0.0-0.0); print("\\n")',"inf 0.0")
main("float-compare","floats",'print(1.5<2.5); print(" "); print(2.0==2.0); print("\\n")',"true true")
main("float-average","floats",'xs:=[2.0,4.0,9.0]; s:=0.0\nfor x in xs { s+=x }\nprint(s/f64(len(xs))); print("\\n")',"5.0")

# ---- 091-100 promises / mixed ----
add("promise-clamp","promises",'fn clamp(x:i64,cap:i64)->i64 promise cap>=0 && cap<=1000000 ensures ret<=cap && ret>=0 { if x<0 {ret 0} if x>cap {ret cap} ret x }\nfn main() !io { print(clamp(150,100)); print(" "); print(clamp(0-5,100)); print(" "); print(clamp(42,100)); print("\\n") }',"100 0 42")
add("promise-transfer","promises",'fn transfer_from(bal:i64,amt:i64)->i64 promise amt>=0 && amt<=bal && bal<=1000000000 ensures ret==bal-amt && ret>=0 { ret bal-amt }\nfn main() !io { print(transfer_from(100,30)); print("\\n") }',"70")
add("promise-sum-slice","promises",'fn total(xs:[]i64)->i64 promise len(xs)<=1000 && each(xs)>=0 && each(xs)<=1000 ensures ret==sum(xs) && ret>=0 { s:=0; for x in xs invariant s==seen && s>=0 { s+=x } ret s }\nfn main() !io { print(total([5,6,7])); print("\\n") }',"18")
add("decreases-countdown","promises",'fn down(n:i64)->i64 promise n>=0 && n<=1000000 ensures ret==n decreases n { if n==0 {ret 0} ret 1+down(n-1) }\nfn main() !io { print(down(50)); print("\\n") }',"50")
main("lcg-random-seeded","mixed",'state:=12345\nfor i in 0..5 { state=(state*1103515245+12345)&2147483647; print(state%100); print(" ") }\nprint("\\n")',
 " ".join(str(((s:=12345, [s:=(s*1103515245+12345)&2147483647 for _ in range(5)])[1][i]%100)) for i in range(5))+" ")
main("run-length-ish","mixed",'s:="aaabbbcc"; runs:=1\nfor i in 1..len(s) { if s[i]!=s[i-1] { runs+=1 } }\nprint(runs); print("\\n")',"3")
main("matrix-multiply-2x2","mixed",'a:=[[1,2],[3,4]]; b:=[[5,6],[7,8]]\nfor i in 0..2 { for j in 0..2 { print(a[i][0]*b[0][j]+a[i][1]*b[1][j]); print(" ") } print("\\n") }',"19 22 \n43 50 ")
main("stack-sim","mixed",'st:=alloc(i64,8); sp:=0\nst[sp]=10; sp+=1; st[sp]=20; sp+=1; st[sp]=30; sp+=1\nsp-=1; print(st[sp]); print(" "); sp-=1; print(st[sp]); print("\\n")',"30 20")
main("queue-ring","mixed",'q:=alloc(i64,4); head:=0; tail:=0\nq[tail%4]=7; tail+=1; q[tail%4]=8; tail+=1; q[tail%4]=9; tail+=1\nprint(q[head%4]); head+=1; print(" "); print(q[head%4]); print("\\n")',"7 8")
main("checksum-bytes","mixed",'s:="humble"; h:=0\nfor c in s { h=(h*31+i64(c))&2147483647 }\nprint(h); print("\\n")',
 str(__import__("functools").reduce(lambda h,c:(h*31+c)&2147483647, b"humble", 0)))

assert len(PROGS)==100, len(PROGS)
assert len({p['slug'] for p in PROGS})==100
manifest=[]
for i,p in enumerate(PROGS,1):
    name=f"{i:03d}-{p['slug']}"
    (ROOT/"programs"/f"{name}.tok").write_text(p["code"])
    (ROOT/"expected"/f"{name}.out").write_text(p["expected"])
    manifest.append(dict(id=i,name=name,category=p["category"],
        program=f"programs/{name}.tok",expected=f"expected/{name}.out",
        expected_stdout=p["expected"]))
(ROOT/"manifest.json").write_text(json.dumps(
  dict(corpus="tok2humble",count=100,language="Tok",
       notes="Deterministic stdout only; no file/env/argv/time/random. Expected computed independently in generate_corpus.py, then verified by compiling+running each program with tokc.py x86_64 (run_crosscheck.py). Humble translation must match expected byte-for-byte.",
       programs=manifest),indent=2)+"\n")
from collections import Counter
print(Counter(p["category"] for p in PROGS))
print("wrote",len(PROGS))
