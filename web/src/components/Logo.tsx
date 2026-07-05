import Image from "next/image";
import Link from "next/link";

type LogoProps = {
  size?: number;
  showText?: boolean;
  href?: string;
  className?: string;
};

export function Logo({
  size = 32,
  showText = true,
  href,
  className = "",
}: LogoProps) {
  const content = (
    <span className={`inline-flex items-center gap-2.5 ${className}`}>
      <Image
        src="/logo.png"
        alt="Plexus"
        width={size}
        height={size}
        className="rounded-lg"
        priority
      />
      {showText && (
        <span className="text-sm font-semibold tracking-wide text-foreground">Plexus</span>
      )}
    </span>
  );

  if (href) {
    return (
      <Link href={href} className="shrink-0">
        {content}
      </Link>
    );
  }

  return content;
}
