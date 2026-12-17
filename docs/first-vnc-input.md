# First-session input in noVNC

With one live token the password file contains the internal password followed by the token password. x11vnc interprets the second of exactly two passwords as view-only by default. The explicit trailing `__BEGIN_VIEWONLY__` boundary keeps both entries interactive. The same rule applies when expiration leaves one live token.

To verify on a fresh container, issue one web VNC token, connect through noVNC and move the pointer over the canvas. Check the pointer coordinates on the X server. Authentication alone succeeds even in view-only mode.
