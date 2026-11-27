export const DISCLAIMER_TEXT =
  "SENTIMI is not a therapist and cannot give medical advice. If you are in crisis, contact local emergency services or a crisis line.";

/** Fixed to the bottom of every page so it is always visible. */
function Disclaimer() {
  return (
    <div
      role="note"
      className="fixed bottom-0 left-0 right-0 z-50 border-t border-amber-300 bg-amber-50 px-4 py-2 text-center text-xs text-amber-900"
    >
      {DISCLAIMER_TEXT}
    </div>
  );
}

export default Disclaimer;
