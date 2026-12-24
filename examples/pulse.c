// Try :symbols. Replace width with missing below, then try :lsp.
unsigned pulse(unsigned width, unsigned gutter) {
    return width > gutter ? width - gutter : 0;
}

int main(void) {
    return pulse(4, 6) != 0;
}
