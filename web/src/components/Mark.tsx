import { useId } from "react";

/** Le V de Vyron : le bras argenté et la lame violet → cyan. */
export function Mark({ className, animate = false }: { className?: string; animate?: boolean }) {
  const id = useId().replace(/:/g, "");
  return (
    <svg className={className} viewBox="0 0 134 80" role="img" aria-label="Vyron">
      <defs>
        <linearGradient id={`chrome-${id}`} x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor="#FFFFFF" />
          <stop offset=".55" stopColor="#C9CCD6" />
          <stop offset="1" stopColor="#7F8497" />
        </linearGradient>
        <linearGradient id={`lame-${id}`} x1="1" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor="#B21CF2" />
          <stop offset=".5" stopColor="#4636E8" />
          <stop offset="1" stopColor="#16D9F5" />
        </linearGradient>
      </defs>
      <polygon points="1.7,14.2 21.7,14.2 58.3,60 50,73.3" fill={`url(#chrome-${id})`} />
      <polygon
        className={animate ? "mark-blade" : undefined}
        points="50,76.7 57.5,46.7 88.3,15 132.5,1.7 111.7,18.3 61.7,65"
        fill={`url(#lame-${id})`}
      />
    </svg>
  );
}
