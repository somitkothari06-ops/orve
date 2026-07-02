import { useEffect } from "react";
import { AnimatePresence, motion, useMotionValue, useSpring, useTransform, useReducedMotion, useScroll } from "motion/react";
/** A number that springs to its target whenever it changes — the count-up
 * effect used across top fintech dashboards (Stripe, Mercury). Honors
 * prefers-reduced-motion by snapping instantly. */
export function CountUp({ value, decimals = 0, prefix = "", suffix = "", className, style, }) {
    const reduce = useReducedMotion();
    const mv = useMotionValue(value);
    const spring = useSpring(mv, { stiffness: 90, damping: 18, mass: 0.6 });
    const text = useTransform(spring, (v) => `${prefix}${v.toLocaleString("en-IN", { minimumFractionDigits: decimals, maximumFractionDigits: decimals })}${suffix}`);
    useEffect(() => {
        if (reduce) {
            mv.jump(value);
        }
        else {
            mv.set(value);
        }
    }, [value, reduce, mv]);
    if (reduce) {
        return (<span className={className} style={style}>
        {`${prefix}${value.toLocaleString("en-IN", { minimumFractionDigits: decimals, maximumFractionDigits: decimals })}${suffix}`}
      </span>);
    }
    return <motion.span className={className} style={style}>{text}</motion.span>;
}
export { AnimatePresence, motion, useReducedMotion, useScroll, useTransform, useSpring, useMotionValue };
