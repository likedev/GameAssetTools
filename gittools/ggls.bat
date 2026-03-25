@echo off
:: ggls.bat - Git Global List & Stage wrapper
:: Installs ggls to a directory already in PATH (npm folder)
:: Usage: ggls <args...>
python -m gittools.ggls %*
