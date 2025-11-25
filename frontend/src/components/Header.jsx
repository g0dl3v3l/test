import React from "react";
import { NavLink } from "react-router-dom";
import Box from "@mui/material/Box";
import Typography from "@mui/material/Typography";
import logo from "../assets/accion-labs-logo.png"; // your left logo

export default function Header({ title = "anomalyzer" }) {
  const RED = "#EA4B54";
  const GRAY = "#878E99";
  const left = "anoma";
  const right = "lyzer";

  return (
    <Box
      sx={{
        display: "grid",
        gridTemplateColumns: "auto 1fr auto",
        alignItems: "center",
        gap: 2,
        mb: 2,
      }}
    >
      {/* Left: logo */}
      <Box component={NavLink} to="/" sx={{ display: "inline-flex", alignItems: "center" }}>
        <Box component="img" src={logo} alt="Logo" sx={{ height: 48 }} />
      </Box>

      {/* Center: two-tone wordmark */}
      <Typography
        component="h1"
        sx={{
          textAlign: "center",
          fontFamily: '"Poppins", system-ui, -apple-system, Segoe UI, Roboto, "Helvetica Neue", Arial, "Noto Sans", sans-serif',
          fontWeight: 700,
          letterSpacing: "0.2px",
          lineHeight: 1.1,
          textTransform: "lowercase",
          userSelect: "none",
        }}
      >
        <Box component="span" sx={{ color: RED }}>{left}</Box>
        <Box component="span" sx={{ color: GRAY }}>{right}</Box>
      </Typography>

      {/* Right spacer keeps the title perfectly centered */}
      <Box sx={{ width: 48, height: 48, visibility: "hidden" }} />
    </Box>
  );
}
