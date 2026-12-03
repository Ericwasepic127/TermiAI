#!/bin/sh
curl -LsSf https://llama.app/install.sh | sh

printf '#!/bin/sh\nexec "$HOME/.local/bin/llama" serve "$@"\n' > ~/.local/bin/llama-server

chmod +x ~/.local/bin/llama-server
