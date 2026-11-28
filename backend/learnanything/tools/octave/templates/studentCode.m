function studentCode(p)
  % runs the student's own code from a file in the work folder, inside the os sandbox
  fid = fopen('student_code.m', 'w');
  fprintf(fid, '%s', p.code);
  fclose(fid);
  run('student_code.m');
end
