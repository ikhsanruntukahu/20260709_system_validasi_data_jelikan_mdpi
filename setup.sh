mkdir -p ~/.streamlit/
echo "\
[server]\n\
headless = true\n\
port = $PORT\n\
maxUploadSize = 50\n\
\n\
[client]\n\
showErrorDetails = false\n\
\n\
" > ~/.streamlit/config.toml
