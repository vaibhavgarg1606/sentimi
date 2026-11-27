import { Route, Routes } from "react-router-dom";
import Chatbot from "./pages/Chatbot";
import ComingSoon from "./pages/ComingSoon";
import Disclaimer from "./components/Disclaimer";
import Home from "./pages/Home";

function App() {
  return (
    // pb-16 reserves room for the fixed disclaimer bar.
    <div className="pb-16">
      <Routes>
        <Route path="/" element={<Home />} />
        <Route path="/chatbot" element={<Chatbot />} />
        <Route path="/login" element={<ComingSoon title="Log in" />} />
        <Route path="/signup" element={<ComingSoon title="Sign up" />} />
        <Route path="/profile" element={<ComingSoon title="Profile" />} />
        <Route path="*" element={<ComingSoon title="Page not found" />} />
      </Routes>
      <Disclaimer />
    </div>
  );
}

export default App;
