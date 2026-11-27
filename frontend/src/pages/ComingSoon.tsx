import Navbar from "../components/Navbar";

function ComingSoon({ title }: { title: string }) {
  return (
    <div className="min-h-screen bg-slate-50 font-sans text-gray-800">
      <Navbar />
      <main className="mx-auto max-w-xl px-6 py-24 text-center">
        <h1 className="text-3xl font-bold mb-4">{title}</h1>
        <p className="inline-block rounded-full bg-amber-100 px-4 py-1 text-sm font-semibold text-amber-900">
          Coming soon
        </p>
        <p className="mt-6 text-gray-600">
          Accounts are not available yet. You can still chat as a guest.
        </p>
      </main>
    </div>
  );
}

export default ComingSoon;
