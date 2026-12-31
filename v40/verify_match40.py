"""Verify complete assignment vectors, including ties, with the archived scalar solver."""
import subprocess, tempfile
from pathlib import Path
from run40 import prev_source, HERE

def main():
    src=prev_source()
    src=src[src.index('struct Cost{'):src.index('struct Job{')]
    code=r"""
#include <algorithm>
#include <iostream>
#include <random>
#if defined(__x86_64__) && defined(__GNUC__)
#include <immintrin.h>
#endif
using namespace std;
""" + src + r"""
#include "matching40.hpp"
int main(){
    mt19937 gen(387123);
    int trials=0, vectorized=0;
    for(int m=1;m<=16;m++)for(int n=1;n<=m;n++)
    for(int z=0;z<(m==16?4096:256);z++){
        Cost a{};
        int lim[]={1,2,5,23,1000,200000,2097152,9000000};
        int w=lim[z%8];
        for(int i=0;i<n;i++)for(int j=0;j<m;j++)
            a.v[i][j]=int(gen()%(2*w-1))-(w-1);
        if(z%8==7)a.v[0][0]=(z%16==7?-1:1)*(1<<21);
        int ref[16],res[16];
        Cost b=a;
        solve(a,n,m,ref,true);
        assign40(b,n,m,res,true);
        if(!equal(ref,ref+n,res)){
            cerr<<"Different assignment "<<n<<" x "<<m<<" trial "<<z<<endl;
            return 1;
        }
#if defined(__x86_64__) && defined(__GNUC__)
        if(m==16&&n>1&&__builtin_cpu_supports("avx2")){
            bool taken=solve16_40(b,n,res);
            if(taken!=(z%8!=7))return 2;
            vectorized+=taken;
        }
#endif
        trials++;
    }
    cout<<"PASS "<<trials<<" exact matchings including "<<vectorized<<" AVX2 cases"<<endl;
}
"""
    with tempfile.TemporaryDirectory() as tmp:
        source=Path(tmp)/'test.cpp'
        binary=Path(tmp)/'matching.exe'
        source.write_text(code,encoding='ascii')
        subprocess.run(['g++','-O3','-std=c++17','-I',str(HERE),str(source),'-o',str(binary)],check=True)
        subprocess.run([str(binary)],check=True)
if __name__=='__main__':
    main()
