<?php

declare(strict_types=1);
// Test-only instrumentation injected via auto_prepend_file, not application boot.
register_shutdown_function(static function (): void {
    fwrite(STDERR, 'TEST_PHP_PEAK_BYTES=' . memory_get_peak_usage(true) . "\n");
});
