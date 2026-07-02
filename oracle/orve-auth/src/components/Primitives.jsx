import { useRef, useEffect, useCallback, useState } from 'react'
import { motion, useInView, useMotionValue, useSpring, useMotionTemplate, AnimatePresence } from 'framer-motion'
import cn from '../lib/utils.js'

// ─── Simplex Noise (inline) ─────────────────────────────────────────────────
function createNoise() {
  const perm = new Uint8Array(512)
  const grad3 = [[1,1,0],[-1,1,0],[1,-1,0],[-1,-1,0],[1,0,1],[-1,0,1],[1,0,-1],[-1,0,-1],[0,1,1],[0,-1,1],[0,1,-1],[0,-1,-1]]
  const p = Array.from({length:256},()=>Math.floor(Math.random()*256))
  for(let i=0;i<512;i++) perm[i]=p[i&255]
  function dot(g,x,y){return g[0]*x+g[1]*y}
  return function noise2D(xin,yin){
    const F2=0.5*(Math.sqrt(3)-1),G2=(3-Math.sqrt(3))/6
    const s=(xin+yin)*F2,i=Math.floor(xin+s),j=Math.floor(yin+s)
    const t=(i+j)*G2,X0=i-t,Y0=j-t,x0=xin-X0,y0=yin-Y0
    const i1=x0>y0?1:0,j1=x0>y0?0:1
    const x1=x0-i1+G2,y1=y0-j1+G2,x2=x0-1+2*G2,y2=y0-1+2*G2
    const ii=i&255,jj=j&255
    const gi0=perm[ii+perm[jj]]%12,gi1=perm[ii+i1+perm[jj+j1]]%12,gi2=perm[ii+1+perm[jj+1]]%12
    let n0=0,n1=0,n2=0
    let t0=0.5-x0*x0-y0*y0;if(t0>=0){t0*=t0;n0=t0*t0*dot(grad3[gi0],x0,y0)}
    let t1=0.5-x1*x1-y1*y1;if(t1>=0){t1*=t1;n1=t1*t1*dot(grad3[gi1],x1,y1)}
    let t2=0.5-x2*x2-y2*y2;if(t2>=0){t2*=t2;n2=t2*t2*dot(grad3[gi2],x2,y2)}
    return 70*(n0+n1+n2)
  }
}
function hexToRgb(hex){
  const r=/^#?([a-f\d]{2})([a-f\d]{2})([a-f\d]{2})$/i.exec(hex)
  return r?[parseInt(r[1],16),parseInt(r[2],16),parseInt(r[3],16)]:[0,0,0]
}

// ─── MeshGradient — animated simplex noise canvas ─────────────────────────
export function MeshGradient({className,colors=["#1a1a2e","#16213e","#0f3460","#e94560","#533483"],speed=0.0004,scale=0.0015,octaves=4}){
  const canvasRef=useRef(null)
  const noiseRef=useRef(createNoise())
  const rafRef=useRef(0)
  const draw=useCallback((time)=>{
    const canvas=canvasRef.current
    if(!canvas)return
    const ctx=canvas.getContext('2d')
    if(!ctx)return
    const w=canvas.width,h=canvas.height
    const noise=noiseRef.current
    const rgbColors=colors.map(hexToRgb)
    const t=time*speed
    const step=4
    const imgData=ctx.createImageData(w,h)
    const data=imgData.data
    for(let y=0;y<h;y+=step){
      for(let x=0;x<w;x+=step){
        let value=0,amplitude=1,frequency=1,maxAmp=0
        for(let o=0;o<octaves;o++){
          const nx=x*scale*frequency+t,ny=y*scale*frequency+t*0.7
          value+=noise(nx,ny)*amplitude
          maxAmp+=amplitude;amplitude*=0.5;frequency*=2
        }
        value=(value/maxAmp+1)*0.5
        const warpX=Math.sin(y*0.003+t*2)*0.1,warpY=Math.cos(x*0.002+t*1.5)*0.1
        const warped=Math.max(0,Math.min(1,value+warpX+warpY))
        const colorPos=warped*(rgbColors.length-1)
        const ci=Math.floor(colorPos),cf=colorPos-ci
        const c1=rgbColors[Math.min(ci,rgbColors.length-1)],c2=rgbColors[Math.min(ci+1,rgbColors.length-1)]
        const r=Math.round(c1[0]+(c2[0]-c1[0])*cf),g=Math.round(c1[1]+(c2[1]-c1[1])*cf),b=Math.round(c1[2]+(c2[2]-c1[2])*cf)
        for(let dy=0;dy<step&&y+dy<h;dy++){
          for(let dx=0;dx<step&&x+dx<w;dx++){
            const idx=((y+dy)*w+(x+dx))*4
            data[idx]=r;data[idx+1]=g;data[idx+2]=b;data[idx+3]=255
          }
        }
      }
    }
    ctx.putImageData(imgData,0,0)
    rafRef.current=requestAnimationFrame(draw)
  },[colors,speed,scale,octaves])
  useEffect(()=>{
    const canvas=canvasRef.current
    if(!canvas)return
    const updateSize=()=>{
      const dpr=Math.min(window.devicePixelRatio,1)
      const rect=canvas.getBoundingClientRect()
      canvas.width=rect.width*dpr*0.25
      canvas.height=rect.height*dpr*0.25
    }
    updateSize()
    window.addEventListener('resize',updateSize)
    rafRef.current=requestAnimationFrame(draw)
    return()=>{cancelAnimationFrame(rafRef.current);window.removeEventListener('resize',updateSize)}
  },[draw])
  return <canvas ref={canvasRef} className={cn('w-full h-full',className)} />
}

// ─── DotPattern — SVG dot grid ────────────────────────────────────────────
export function DotPattern({className,dotRadius=1,spacing=24,color='rgba(255,255,255,0.15)',radialFade=true,children}){
  const id1=Math.random().toString(36).slice(2)
  const id2=Math.random().toString(36).slice(2)
  const id3=Math.random().toString(36).slice(2)
  return(
    <div className={cn('relative',className)}>
      <svg className='absolute inset-0 w-full h-full' aria-hidden='true'>
        <defs>
          <pattern id={id1} x={0} y={0} width={spacing} height={spacing} patternUnits='userSpaceOnUse'>
            <circle cx={spacing/2} cy={spacing/2} r={dotRadius} fill={color} opacity='1' />
          </pattern>
          {radialFade&&(<><radialGradient id={id2} cx='50%' cy='50%' r='50%'>
            <stop offset='0%' stopColor='white' /><stop offset='100%' stopColor='black' />
          </radialGradient>
          <mask id={id3}><rect width='100%' height='100%' fill={`url(#${id2})`} /></mask></>)}
        </defs>
        <rect width='100%' height='100%' fill={`url(#${id1})`} mask={radialFade?`url(#${id3})`:undefined} />
      </svg>
      {children&&<div className='relative z-10'>{children}</div>}
    </div>
  )
}

// ─── GridPattern ──────────────────────────────────────────────────────────
export function GridPattern({className,cellSize=40,color='rgba(255,255,255,0.04)',lineWidth=1,radialFade=true,children}){
  const id1=Math.random().toString(36).slice(2),id2=Math.random().toString(36).slice(2),id3=Math.random().toString(36).slice(2)
  return(
    <div className={cn('relative',className)}>
      <svg className='absolute inset-0 w-full h-full' aria-hidden='true'>
        <defs>
          <pattern id={id1} width={cellSize} height={cellSize} patternUnits='userSpaceOnUse'>
            <path d={`M ${cellSize} 0 L 0 0 0 ${cellSize}`} fill='none' stroke={color} strokeWidth={lineWidth} />
          </pattern>
          {radialFade&&(<><radialGradient id={id2} cx='50%' cy='50%' r='50%'>
            <stop offset='0%' stopColor='white' /><stop offset='70%' stopColor='white' /><stop offset='100%' stopColor='black' />
          </radialGradient>
          <mask id={id3}><rect width='100%' height='100%' fill={`url(#${id2})`} /></mask></>)}
        </defs>
        <rect width='100%' height='100%' fill={`url(#${id1})`} mask={radialFade?`url(#${id3})`:undefined} />
      </svg>
      {children&&<div className='relative z-10'>{children}</div>}
    </div>
  )
}

// ─── FilmGrain — canvas noise overlay ─────────────────────────────────────
export function FilmGrain({className,intensity=0.06,fps=12,blendMode='overlay'}){
  const canvasRef=useRef(null)
  useEffect(()=>{
    const canvas=canvasRef.current;if(!canvas)return
    const ctx=canvas.getContext('2d');if(!ctx)return
    const updateSize=()=>{canvas.width=Math.ceil(canvas.offsetWidth*0.5);canvas.height=Math.ceil(canvas.offsetHeight*0.5)}
    updateSize();window.addEventListener('resize',updateSize)
    let lastFrame=0,raf;const interval=fps>0?1000/fps:0
    const render=(time)=>{if(fps>0&&time-lastFrame<interval){raf=requestAnimationFrame(render);return}
      lastFrame=time;const w=canvas.width,h=canvas.height,imgData=ctx.createImageData(w,h),data=imgData.data
      for(let i=0;i<data.length;i+=4){const v=Math.random()*255;data[i]=v;data[i+1]=v;data[i+2]=v;data[i+3]=255}
      ctx.putImageData(imgData,0,0);if(fps>0)raf=requestAnimationFrame(render)}
    raf=requestAnimationFrame(render)
    return()=>{cancelAnimationFrame(raf);window.removeEventListener('resize',updateSize)}
  },[fps])
  return <canvas ref={canvasRef} className={cn('absolute inset-0 w-full h-full pointer-events-none',className)} style={{opacity:intensity,mixBlendMode:blendMode}} />
}

// ─── ScrollReveal — scroll-triggered animation ────────────────────────────
const revealVariants={
  'fade-up':{initial:{opacity:0,y:40},animate:{opacity:1,y:0}},
  'fade-down':{initial:{opacity:0,y:-40},animate:{opacity:1,y:0}},
  'fade-left':{initial:{opacity:0,x:-40},animate:{opacity:1,x:0}},
  'fade-right':{initial:{opacity:0,x:40},animate:{opacity:1,x:0}},
  'zoom-in':{initial:{opacity:0,scale:0.8},animate:{opacity:1,scale:1}},
  'zoom-out':{initial:{opacity:0,scale:1.2},animate:{opacity:1,scale:1}},
  'flip-up':{initial:{opacity:0,rotateX:45},animate:{opacity:1,rotateX:0}},
  'blur-in':{initial:{opacity:0,filter:'blur(12px)'},animate:{opacity:1,filter:'blur(0px)'}},
}
export function ScrollReveal({children,className,variant='fade-up',delay=0,duration=0.6,once=true,amount=0.3}){
  const ref=useRef(null)
  const isInView=useInView(ref,{once,amount})
  const v=revealVariants[variant]
  return(
    <motion.div ref={ref} initial={v.initial} animate={isInView?v.animate:v.initial}
      transition={{duration,delay,ease:[0.16,1,0.3,1]}} className={className} style={{transformPerspective:1000}}>
      {children}
    </motion.div>
  )
}
export function StaggerReveal({children,className,childClassName,variant='fade-up',staggerDelay=0.1,once=true}){
  const ref=useRef(null)
  const isInView=useInView(ref,{once,amount:0.2})
  const v=revealVariants[variant]
  return(
    <div ref={ref} className={className}>
      {children.map((child,i)=>(
        <motion.div key={i} initial={v.initial} animate={isInView?v.animate:v.initial}
          transition={{duration:0.5,delay:i*staggerDelay,ease:[0.16,1,0.3,1]}} className={childClassName} style={{transformPerspective:1000}}>
          {child}
        </motion.div>
      ))}
    </div>
  )
}

// ─── TextReveal — word-by-word reveal ─────────────────────────────────────
export function TextReveal({text,className,delay=0,as:Tag='div'}){
  const ref=useRef(null)
  const isInView=useInView(ref,{once:true,amount:0.5})
  const words=text.split(' ')
  return(
    <Tag ref={ref} className={className} style={{display:'flex',flexWrap:'wrap',gap:'0.5rem'}}>
      {words.map((word,i)=>(
        <motion.span key={i} initial={{opacity:0,y:20,filter:'blur(4px)'}}
          animate={isInView?{opacity:1,y:0,filter:'blur(0px)'}:{}}
          transition={{duration:0.4,delay:delay+i*0.05,ease:[0.16,1,0.3,1]}}>{word}</motion.span>
      ))}
    </Tag>
  )
}

// ─── TextScramble ─────────────────────────────────────────────────────────
const CHARS='ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789!@#$%&*'
export function TextScramble({text,className,trigger='mount',duration=1500,charset=CHARS,speed=50,onComplete,as:Tag='span'}){
  const [displayText,setDisplayText]=useState(trigger==='mount'?'':text)
  const [isScrambling,setIsScrambling]=useState(false)
  const [hasTriggered,setHasTriggered]=useState(false)
  const observerRef=useRef(null)
  const scramble=useCallback(()=>{
    if(isScrambling)return
    setIsScrambling(true)
    const chars=text.split(''),resolved=new Array(chars.length).fill(false)
    const startTime=Date.now()
    const interval=setInterval(()=>{
      const elapsed=Date.now()-startTime,progress=Math.min(elapsed/duration,1)
      const resolveCount=Math.floor(progress*chars.length)
      for(let i=0;i<resolveCount;i++)resolved[i]=true
      const result=chars.map((char,i)=>{if(resolved[i])return char;if(char===' ')return ' ';return charset[Math.floor(Math.random()*charset.length)]}).join('')
      setDisplayText(result)
      if(progress>=1){clearInterval(interval);setDisplayText(text);setIsScrambling(false);onComplete?.()}
    },speed)
    return()=>clearInterval(interval)
  },[text,duration,charset,speed,isScrambling,onComplete])
  useEffect(()=>{if(trigger==='mount'&&!hasTriggered){setHasTriggered(true);scramble()}},[trigger,hasTriggered,scramble])
  useEffect(()=>{if(trigger!=='inView'||!observerRef.current)return;const el=observerRef.current;const observer=new IntersectionObserver(([entry])=>{if(entry.isIntersecting&&!hasTriggered){setHasTriggered(true);scramble()}},{threshold:0.5});observer.observe(el);return()=>observer.disconnect()},[trigger,hasTriggered,scramble])
  const hoverProps=trigger==='hover'?{onMouseEnter:scramble}:{}
  return <span ref={observerRef} style={{display:'contents'}}><Tag className={className} {...hoverProps}>{displayText||text}</Tag></span>
}

// ─── SpotlightCard — cursor-tracking radial spotlight ─────────────────────
export function SpotlightCard({children,className,spotlightColor='rgba(255,255,255,0.08)',radius=350}){
  const mouseX=useMotionValue(0);const mouseY=useMotionValue(0)
  function handleMouseMove({currentTarget,clientX,clientY}){
    const{left,top}=currentTarget.getBoundingClientRect()
    mouseX.set(clientX-left);mouseY.set(clientY-top)
  }
  return(
    <div onMouseMove={handleMouseMove} className={cn('spotlight-card',className)}>
      <motion.div className='spotlight-card-glow' style={{background:useMotionTemplate`radial-gradient(${radius}px circle at ${mouseX}px ${mouseY}px, ${spotlightColor}, transparent 80%)`}} />
      <div className='relative z-10'>{children}</div>
    </div>
  )
}

// ─── Magnetic — cursor-following attraction ───────────────────────────────
export function Magnetic({children,className,strength=0.35,radius=200,springConfig={stiffness:150,damping:15}}){
  const ref=useRef(null)
  const x=useMotionValue(0);const y=useMotionValue(0)
  const springX=useSpring(x,springConfig);const springY=useSpring(y,springConfig)
  function handleMouseMove(e){
    if(!ref.current)return
    const rect=ref.current.getBoundingClientRect()
    const centerX=rect.left+rect.width/2,centerY=rect.top+rect.height/2
    const distX=e.clientX-centerX,distY=e.clientY-centerY
    const distance=Math.sqrt(distX*distX+distY*distY)
    if(distance<radius){x.set(distX*strength);y.set(distY*strength)}
  }
  function handleMouseLeave(){x.set(0);y.set(0)}
  return <motion.div ref={ref} onMouseMove={handleMouseMove} onMouseLeave={handleMouseLeave} style={{x:springX,y:springY}} className={cn('inline-block',className)}>{children}</motion.div>
}

export function MagneticButton({children,className,onClick}){
  return(
    <Magnetic strength={0.3}>
      <motion.button onClick={onClick} whileTap={{scale:0.95}} className={cn('magnetic-btn',className)}>
        {children}
      </motion.button>
    </Magnetic>
  )
}
