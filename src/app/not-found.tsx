import Link from "next/link";

export default function NotFound() {
  return (
    <section className="dg-card mx-auto my-16 max-w-lg p-8 text-center">
      <h1 className="font-serif text-2xl font-semibold text-[#0f172a]">Page not found</h1>
      <p className="mt-2 text-sm text-[#475569]">
        The commercial desk route you requested does not exist or has been removed.
      </p>
      <div className="mt-6 flex justify-center">
        <Link href="/" className="dg-btn-primary">
          Return to Deal Desk
        </Link>
      </div>
    </section>
  );
}
