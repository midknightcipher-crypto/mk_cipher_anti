export default function HomeLoading() {
  return (
    <div>
      <div className="min-h-[78vh] w-full animate-pulse bg-neutral-200" />
      <div className="container py-20">
        <div className="mb-10 h-10 w-64 animate-pulse bg-neutral-200" />
        <div className="grid grid-cols-2 gap-6 lg:grid-cols-4">
          {[0, 1, 2, 3].map((idx) => (
            <div key={idx} className="space-y-3">
              <div className="aspect-[3/4] w-full animate-pulse bg-neutral-200" />
              <div className="h-3 w-1/3 animate-pulse bg-neutral-200" />
              <div className="h-4 w-3/4 animate-pulse bg-neutral-200" />
              <div className="h-4 w-1/4 animate-pulse bg-neutral-200" />
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
