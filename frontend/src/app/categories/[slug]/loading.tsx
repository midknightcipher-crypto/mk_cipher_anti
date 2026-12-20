export default function CategoryLoading() {
  return (
    <div>
      <div className="h-[300px] w-full animate-pulse bg-neutral-200" />
      <div className="overflow-hidden border-b border-hairline bg-white">
        <div className="container flex gap-6 overflow-x-hidden py-7">
          {[0, 1, 2, 3, 4, 5].map((idx) => (
            <div key={idx} className="flex shrink-0 flex-col items-center gap-2">
              <div className="h-20 w-20 animate-pulse rounded-full bg-neutral-200" />
              <div className="h-3 w-14 animate-pulse bg-neutral-200" />
            </div>
          ))}
        </div>
      </div>
      <div className="container py-12">
        <div className="mb-8 h-9 w-full animate-pulse bg-neutral-200" />
        <div className="grid grid-cols-2 gap-6 lg:grid-cols-4">
          {[0, 1, 2, 3].map((idx) => (
            <div key={idx} className="space-y-3">
              <div className="aspect-[3/4] animate-pulse bg-neutral-200" />
              <div className="h-3 w-1/3 animate-pulse bg-neutral-200" />
              <div className="h-4 w-3/4 animate-pulse bg-neutral-200" />
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
